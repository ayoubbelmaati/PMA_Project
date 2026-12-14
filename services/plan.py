"""Génération RAG des plans et rendu/export du Gantt numéroté."""
from datetime import date, timedelta
import html
import re

from services.llm import generate_answer, LLMUnavailableError, NO_INFO_MESSAGE
from services.rag import build_context, get_context, get_sources


class PlanError(Exception):
    pass


def _format_project(data):
    team = "; ".join(
        f"{person.get('name', '')} ({person.get('role', 'rôle à préciser')})"
        for person in data.get("team", [])
    ) or "À définir"
    deliverables = "; ".join(data.get("deliverables", [])) or "À définir"
    risks = "; ".join(data.get("risks", [])) or "À identifier"
    return (
        f"Nom : {data['name']}\nObjectif : {data.get('objective', '')}\n"
        f"Contexte : {data.get('context', '')}\nDate de début : {data.get('starts_on', 'à définir')}\n"
        f"Durée : {data.get('duration_days', 'à définir')} jours\nBudget : {data.get('budget', 'à définir')}\n"
        f"Équipe et rôles : {team}\nLivrables : {deliverables}\n"
        f"Contraintes : {data.get('constraints', 'aucune précisée')}\nRisques initiaux : {risks}"
    )


def _gantt_instructions():
    return (
        "Ajoute une section « Gantt numéroté » contenant un véritable planning visuel sous forme de "
        "tableau Markdown avec exactement ces colonnes : numéro, tâche, début, fin, durée (jours), "
        "responsable. Numérote les tâches dans l'ordre (01, 02, 03...). Les dates doivent être au "
        "format AAAA-MM-JJ, cohérentes avec la date de début et la durée du projet. Signale les "
        "estimations et dépendances sans inventer de dates précises lorsque les informations manquent. "
        "Exemple de ligne : | 01 | Cadrer le besoin | 2026-01-05 | 2026-01-07 | 3 jours | Chef de projet |."
    )


def generate_plan(data, current_plan=None, requested_change=None):
    brief = _format_project(data)
    if current_plan:
        prompt = (
            f"Projet :\n{brief}\n\nPlan actuel à conserver et améliorer :\n{current_plan}\n\n"
            f"Modification demandée : {requested_change}\n\n"
            "Réécris le plan complet, garde les parties valides et applique la modification. "
            + _gantt_instructions()
        )
    else:
        prompt = (
            f"Établis un plan de projet complet de l'initialisation à la clôture pour ce projet :\n{brief}\n\n"
            "Réponds en détail avec : périmètre et objectifs, hypothèses, phases, jalons, tâches avec "
            "durées et responsables, ressources et coûts dans la limite du budget, risques avec "
            "probabilité/impact/traitement, contraintes et KPI. Indique les données à confirmer. "
            + _gantt_instructions()
        )
    queries = [
        "PM² gestion de projet cycle de vie phases gouvernance rôles artefacts livrables jalons "
        "planification risques qualité suivi contrôle clôture ressources et indicateurs",
        f"{data.get('name', '')} {data.get('objective', '')[:220]} risques livrables calendrier "
        "ressources responsabilités planning projet PM²",
    ]
    hits = []
    seen = set()
    for query in queries:
        retrieved = get_context(question=query, k=8, min_score=0.10)
        for hit in retrieved["results"]:
            key = (hit.get("source"), hit.get("page"), hit.get("chunk"))
            if key not in seen:
                seen.add(key)
                hits.append(hit)
    hits.sort(key=lambda hit: hit.get("score", 0), reverse=True)

    # Repli sur les meilleurs passages même si leur score est inférieur au seuil habituel.
    if not hits:
        hits = get_context(
            question="PM² phases de projet jalons planification risques livrables",
            k=8, min_score=None,
        )["results"]
    if not hits:
        raise PlanError("L'index documentaire est vide. Lance python -m services.ingest puis réessaie.")

    selected_hits = hits[:12]
    # Le brief utilisateur est une source de faits sur son projet, même si les
    # documents PM² ne couvrent pas son sujet métier. Le RAG apporte la méthode;
    # le modèle peut alors bâtir un plan contextualisé sans inventer de faits.
    project_facts = (
        "Faits du projet fournis par l'utilisateur (à utiliser comme données du projet, "
        "pas comme faits issus des documents) :\n" + brief + "\n\n"
    )
    document_context = build_context(
        selected_hits, max_chars=max(1, 12000 - len(project_facts))
    )
    context = project_facts + document_context
    if not context:
        raise PlanError("Aucun extrait documentaire exploitable n'a été retrouvé.")
    try:
        answer = generate_answer(prompt, context)
    except LLMUnavailableError as exc:
        raise PlanError("Le service de génération est temporairement indisponible. Réessaie dans un instant.") from exc
    if answer.strip().startswith(NO_INFO_MESSAGE[:40]):
        raise PlanError("Les passages retrouvés ne détaillent pas assez cette demande. Essaie de préciser l'objectif du projet.")
    return {"markdown": answer, "sources": get_sources(selected_hits)}


def parse_gantt_tasks(markdown):
    """Lit les lignes du tableau Gantt généré et ignore les dates invalides."""
    tasks = []
    in_gantt = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,4}\s+.*gantt", stripped, re.IGNORECASE):
            in_gantt = True
            continue
        if in_gantt and stripped.startswith("#"):
            break
        if not in_gantt or "|" not in stripped:
            continue
        cells = [cell.strip().strip("*") for cell in stripped.strip("|").split("|")]
        if len(cells) < 6 or not cells[0].isdigit():
            continue
        try:
            starts = date.fromisoformat(cells[2][:10])
            ends = date.fromisoformat(cells[3][:10])
        except ValueError:
            continue
        if ends < starts:
            continue
        tasks.append({
            "number": cells[0].zfill(2), "task": cells[1],
            "start": starts, "end": ends,
            "duration": cells[4], "owner": cells[5],
        })
    return tasks


def gantt_svg(markdown):
    """Produit un Gantt SVG numéroté à partir du tableau du plan."""
    tasks = parse_gantt_tasks(markdown)
    if not tasks:
        return ""
    first = min(task["start"] for task in tasks)
    last = max(task["end"] for task in tasks)
    total_days = max(1, (last - first).days + 1)
    left, chart_width = 420, 730
    top, row_height = 78, 38
    width, height = left + chart_width + 28, top + row_height * len(tasks) + 24
    parts = [
        f'<div style="width:100%;overflow-x:auto"><svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Diagramme de Gantt numéroté">',
        '<style>text{font-family:Arial,sans-serif;fill:#30223c}.grid{stroke:#ded8e5;stroke-width:1}'
        '.bar{rx:6;ry:6}.axis{font-size:12px}.label{font-size:13px}</style>',
        f'<text x="{left}" y="24" font-size="17" font-weight="700">Planning Gantt numéroté</text>',
    ]
    for tick in range(5):
        day_offset = round((total_days - 1) * tick / 4)
        x = left + chart_width * tick / 4
        label = (first + timedelta(days=day_offset)).strftime("%d/%m/%Y")
        parts.append(f'<line class="grid" x1="{x:.1f}" y1="46" x2="{x:.1f}" y2="{height-12}"/>')
        parts.append(f'<text class="axis" x="{x:.1f}" y="42" text-anchor="middle">{label}</text>')
    palette = ["#6D28D9", "#0891B2", "#059669", "#D97706", "#DB2777"]
    for index, task in enumerate(tasks):
        y = top + index * row_height
        label = html.escape(f"{task['number']} · {task['task'][:38]} — {task['owner'][:22]}")
        offset = (task["start"] - first).days
        duration = max(1, (task["end"] - task["start"]).days + 1)
        x = left + chart_width * offset / total_days
        bar_width = max(4, chart_width * duration / total_days)
        color = palette[index % len(palette)]
        parts.append(f'<text class="label" x="8" y="{y+17}">{label}</text>')
        parts.append(f'<rect class="bar" x="{x:.1f}" y="{y}" width="{bar_width:.1f}" height="23" fill="{color}"/>')
        parts.append(f'<text x="{x+6:.1f}" y="{y+16}" style="fill:white;font-size:11px">{task["number"]}</text>')
    parts.append("</svg></div>")
    return "".join(parts)


def export_docx(project, plan):
    from io import BytesIO
    from docx import Document

    document = Document()
    document.add_heading(project.get("name") or "Plan de projet", 0)
    document.add_paragraph(project.get("objective") or "")
    markdown = plan.get("markdown", "")
    in_gantt = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,4}\s+.*gantt", stripped, re.IGNORECASE):
            in_gantt = True
            continue
        if in_gantt and stripped.startswith("#"):
            in_gantt = False
        elif in_gantt:
            continue
        if not stripped:
            continue
        if stripped.startswith("### "):
            document.add_heading(stripped[4:], level=3)
        elif stripped.startswith("## "):
            document.add_heading(stripped[3:], level=2)
        elif stripped.startswith("# "):
            document.add_heading(stripped[2:], level=1)
        elif stripped.startswith(("- ", "* ")):
            document.add_paragraph(stripped[2:], style="List Bullet")
        else:
            document.add_paragraph(stripped)

    tasks = parse_gantt_tasks(markdown)
    if tasks:
        document.add_heading("Gantt numéroté", level=2)
        table = document.add_table(rows=1, cols=6)
        table.style = "Light Shading Accent 1"
        for cell, label in zip(table.rows[0].cells, ("N°", "Tâche", "Début", "Fin", "Durée", "Responsable")):
            cell.text = label
        for task in tasks:
            cells = table.add_row().cells
            values = (
                task["number"], task["task"], task["start"].isoformat(),
                task["end"].isoformat(), task["duration"], task["owner"],
            )
            for cell, value in zip(cells, values):
                cell.text = value

    if plan.get("sources"):
        document.add_heading("Sources", level=2)
        for source in plan["sources"]:
            document.add_paragraph(source, style="List Bullet")
    output = BytesIO()
    document.save(output)
    return output.getvalue()

