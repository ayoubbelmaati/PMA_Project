"""Génération RAG des plans et rendu/export du Gantt numéroté."""
from datetime import date, timedelta
import html
import re

from services.llm import generate_answer, LLMUnavailableError, NO_INFO_MESSAGE
from services.rag import build_context, get_context, get_sources


class PlanError(Exception):
    pass


METHODOLOGY_GUIDANCE = {
    "PM² (prédictif)": "Organise le projet autour de l'initiation, la planification, l'exécution, le suivi et contrôle transversal, puis la clôture, avec des jalons de décision.",
    "Cascade (Waterfall)": "Planifie des phases séquentielles : besoins, conception, réalisation, vérification/recette, déploiement et clôture. Fais valider les livrables avant le passage à la phase suivante.",
    "Cycle en V": "Relie chaque niveau de spécification à son niveau de test : besoins/recette, architecture/tests système, conception/tests d'intégration, développement/tests unitaires. Planifie les validations correspondantes.",
    "Agile — Scrum": "Travaille par incréments en sprints : vision et backlog produit, planification de sprint, réalisation et tests, revue, rétrospective, puis livraison. Indique les hypothèses de durée des sprints.",
    "Agile — Kanban": "Organise un flux continu avec étapes explicites du backlog à la livraison, limites de travaux en cours, validation continue et suivi du délai de cycle. Ne crée pas de sprints fixes.",
    "Hybride (prédictif + Agile)": "Combine des jalons et validations de gouvernance prédictifs avec des lots de réalisation itératifs. Indique clairement quelles parties suivent chaque approche.",
}


def _methodology_profile(methodology):
    value = (methodology or "PM² (prédictif)").casefold()
    if "scrum" in value:
        return "scrum"
    if "kanban" in value:
        return "kanban"
    if "cycle en v" in value or value.strip() == "v":
        return "v"
    if "waterfall" in value or "cascade" in value:
        return "waterfall"
    if "hybride" in value or "hybrid" in value:
        return "hybrid"
    return "pm2"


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
        f"Contraintes : {data.get('constraints', 'aucune précisée')}\nRisques initiaux : {risks}\n"
        f"Méthodologie choisie : {data.get('methodology', 'PM² (prédictif)')}\n"
        f"Règles de planification à suivre : {METHODOLOGY_GUIDANCE.get(data.get('methodology'), 'Suis la méthode choisie par la personne; si sa structure est inconnue, signale les phases et pratiques à confirmer au lieu de les présenter comme des exigences établies.')}"
    )


def _gantt_instructions():
    return (
        "OBLIGATOIRE : termine la réponse par une section 'Gantt numéroté' et son tableau Markdown, "
        "car l'application transforme ce tableau en diagramme graphique animé. Utilise exactement "
        "les colonnes : numéro | tâche | début | fin | durée (jours) | responsable. Donne au moins "
        "une ligne par tâche planifiée et numérote dans l'ordre (01, 02, 03...). Les dates doivent "
        "être au format AAAA-MM-JJ, cohérentes avec la date de début et la durée du projet. Signale les "
        "estimations et dépendances sans inventer de dates précises lorsque les informations manquent. "
        "Exemple de ligne : | 01 | Cadrer le besoin | 2026-01-05 | 2026-01-07 | 3 jours | Chef de projet |."
    )


def generate_plan(data, current_plan=None, requested_change=None):
    brief = _format_project(data)
    if current_plan:
        prompt = (
            f"Projet :\n{brief}\n\nPlan actuel à conserver et améliorer :\n{current_plan}\n\n"
            f"Modification demandée : {requested_change}\n\n"
            "Réécris le plan complet en 900 mots maximum, garde les parties valides, applique la modification "
            "et ne laisse aucun titre sans contenu. Respecte la méthodologie choisie dans les faits du projet "
            "et rappelle-la clairement au début du plan. "
            + _gantt_instructions()
        )
    else:
        prompt = (
            f"Établis un plan de projet complet de l'initialisation à la clôture pour ce projet :\n{brief}\n\n"
            "Réponds de façon structurée en 900 mots maximum avec : périmètre et objectifs, hypothèses, phases, jalons, tâches avec "
            "durées et responsables, ressources et coûts dans la limite du budget, risques avec "
            "probabilité/impact/traitement, contraintes et KPI. Indique les données à confirmer. "
            "Rappelle la méthodologie retenue au début. Fais correspondre les phases, les tâches et le calendrier à cette méthode. "
            + _gantt_instructions()
        )
    queries = [
        "PM² gestion de projet cycle de vie phases gouvernance rôles artefacts livrables jalons "
        "planification risques qualité suivi contrôle clôture ressources et indicateurs",
        f"{data.get('methodology', 'PM²')} {data.get('name', '')} {data.get('objective', '')[:220]} risques livrables calendrier "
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
    plan = {
        "markdown": answer,
        "sources": get_sources(selected_hits),
        "methodology": data.get("methodology", "PM² (prédictif)"),
    }
    return ensure_gantt(plan, data)


def ensure_gantt(plan, project):
    """Ajoute un calendrier estimatif si le LLM n'a pas rendu de tableau exploitable."""
    methodology = project.get("methodology") or plan.get("methodology") or "PM² (prédictif)"
    plan = {**plan, "methodology": methodology}
    markdown = plan.get("markdown", "")
    if parse_gantt_tasks(markdown):
        return plan

    try:
        starts = date.fromisoformat(str(project.get("starts_on", ""))[:10])
    except ValueError:
        starts = date.today()
    duration = max(1, int(project.get("duration_days") or 30))
    deliverables = project.get("deliverables") or []
    deliverable_label = ", ".join(deliverables) or "livrables à confirmer"
    profile = _methodology_profile(methodology)
    schedules = {
        "pm2": [
            ("Initiation et cadrage", 0, .15),
            ("Planification et validation du plan", .15, .35),
            (f"Exécution : {deliverable_label}", .35, .80),
            ("Suivi, contrôle et recette", .80, .95),
            ("Clôture et transfert", .95, 1),
        ],
        "waterfall": [
            ("Expression et validation des besoins", 0, .15),
            ("Conception et architecture", .15, .35),
            (f"Réalisation : {deliverable_label}", .35, .75),
            ("Vérification, tests et recette", .75, .95),
            ("Déploiement et clôture", .95, 1),
        ],
        "v": [
            ("Analyse des besoins et critères de recette", 0, .15),
            ("Architecture et tests système", .15, .35),
            (f"Conception détaillée et réalisation : {deliverable_label}", .35, .70),
            ("Tests unitaires, intégration et système", .70, .90),
            ("Recette utilisateur et déploiement", .90, 1),
        ],
        "scrum": [
            ("Vision produit et backlog initial", 0, .18),
            ("Préparation et planification des sprints", .12, .25),
            (f"Sprints : réalisation et tests des incréments ({deliverable_label})", .20, .80),
            ("Revues de sprint, retours et recette", .65, .95),
            ("Mise en production et rétrospective finale", .90, 1),
        ],
        "kanban": [
            ("Définition du flux et constitution du backlog", 0, .18),
            (f"Réalisation continue des éléments : {deliverable_label}", .15, .90),
            ("Revue et tests continus", .15, .95),
            ("Livraisons progressives et validation", .65, 1),
            ("Bilan du flux et clôture", .90, 1),
        ],
        "hybrid": [
            ("Cadrage et jalons de gouvernance", 0, .15),
            ("Architecture et plan de référence", .10, .30),
            (f"Lots itératifs : réalisation des livrables ({deliverable_label})", .25, .80),
            ("Validations, recette et jalons de décision", .75, .95),
            ("Mise en service et clôture", .93, 1),
        ],
    }
    phases = schedules.get(profile, schedules["pm2"])
    members = project.get("team") or []
    owner = "À définir"
    if members:
        first_member = members[0]
        name, role = first_member.get("name"), first_member.get("role")
        owner = f"{name} ({role})" if name and role else name or role or owner
    rows = [
        "| Numéro | Tâche | Début | Fin | Durée (jours) | Responsable |",
        "|---|---|---|---|---:|---|",
    ]
    cursor = starts
    for index, (phase, start_fraction, end_fraction) in enumerate(phases):
        start_offset = min(duration - 1, int(start_fraction * duration))
        end_offset = min(duration - 1, max(start_offset, int(end_fraction * duration + .999999) - 1))
        task_start = starts + timedelta(days=start_offset)
        ends = starts + timedelta(days=end_offset)
        task_duration = (ends - task_start).days + 1
        rows.append(
            f"| {index + 1:02d} | {phase} *(estimation à confirmer)* | "
            f"{task_start.isoformat()} | {ends.isoformat()} | {task_duration} | {owner} |"
        )
    gantt_section = "\n\n### Gantt numéroté\n\n" + "\n".join(rows)
    return {**plan, "markdown": markdown.rstrip() + gantt_section, "gantt_estimated": True}


def parse_gantt_tasks(markdown):
    """Lit le tableau Gantt malgré des variations mineures de titre et de format."""
    tasks = []
    in_gantt = False
    found_gantt_heading = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,4}\s+.*gantt", stripped, re.IGNORECASE):
            in_gantt = True
            found_gantt_heading = True
            continue
        if in_gantt and stripped.startswith("#"):
            break
        if "|" not in stripped or (found_gantt_heading and not in_gantt):
            continue
        cells = [cell.strip().strip("*") for cell in stripped.strip("|").split("|")]
        if len(cells) < 6 or re.fullmatch(r"\s*[-: ]+\s*", "".join(cells)):
            continue

        # Accepte les tableaux dont l'en-tête ou la numérotation varie légèrement.
        first_cell = re.sub(r"[*`]", "", cells[0]).strip()
        number_match = re.match(r"^(?:tâche\s*)?(\d{1,3})(?:\s*[.)-])?\s*$", first_cell, re.IGNORECASE)
        if not number_match:
            continue
        date_cells = []
        for cell_index, cell in enumerate(cells):
            date_match = re.search(r"\d{4}-\d{2}-\d{2}", cell)
            if date_match:
                try:
                    date_cells.append((cell_index, date.fromisoformat(date_match.group(0))))
                except ValueError:
                    pass
        if len(date_cells) < 2:
            continue
        start_index, starts = date_cells[0]
        end_index, ends = date_cells[1]
        if start_index == 1:
            task_name = cells[1]
        else:
            task_name = next((cell for cell in cells[1:] if cell and not re.search(r"\d{4}-\d{2}-\d{2}", cell)), "Tâche")
        owner = cells[-1] if cells[-1] else "À définir"
        if owner == task_name or re.search(r"\d{4}-\d{2}-\d{2}", owner):
            owner = "À définir"
        if ends < starts:
            continue
        tasks.append({
            "number": number_match.group(1).zfill(2), "task": task_name,
            "start": starts, "end": ends,
            "duration": cells[-2] if len(cells) >= 5 else "", "owner": owner,
        })
    return tasks


def markdown_without_gantt(markdown):
    """Retire la table Gantt du texte, car elle est rendue en graphique séparé."""
    kept = []
    skipping = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,4}\s+.*gantt", stripped, re.IGNORECASE):
            skipping = True
            continue
        if skipping and stripped.startswith("#"):
            skipping = False
        if not skipping:
            kept.append(line)
    while kept and not kept[-1].strip():
        kept.pop()
    while kept and re.match(r"^#{1,4}\s+", kept[-1].strip()):
        kept.pop()
        while kept and not kept[-1].strip():
            kept.pop()
    return "\n".join(kept).strip()


def gantt_svg(markdown):
    """Produit un diagramme Gantt animé et numéroté à partir du plan."""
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
        f'width="{width}px" height="{height}px" style="display:block" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Diagramme de Gantt numéroté">',
        '<style>text{font-family:Arial,sans-serif;fill:#30223c}.grid{stroke:#ded8e5;stroke-width:1}'
        '.separator{stroke:#ece7f1;stroke-width:1}'
        '.bar{rx:7;ry:7}.axis{font-size:12px;fill:#655873}.label{font-size:13px;font-weight:600}'
        '.owner{font-size:11px;fill:#786b83}.badge{fill:#5d0282}.badge-text{fill:#fff;font-size:11px;font-weight:700}</style>',
        f'<text x="8" y="24" font-size="17" font-weight="700">Diagramme de Gantt · {len(tasks)} tâches</text>',
        f'<text x="8" y="56" class="axis">TÂCHE / RESPONSABLE</text>',
        f'<text x="{left}" y="56" class="axis">CALENDRIER</text>',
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
        label = html.escape(task["task"][:42])
        owner = html.escape(task["owner"][:42])
        offset = (task["start"] - first).days
        duration = max(1, (task["end"] - task["start"]).days + 1)
        x = left + chart_width * offset / total_days
        bar_width = max(4, chart_width * duration / total_days)
        color = palette[index % len(palette)]
        parts.append(f'<circle class="badge" cx="20" cy="{y+10}" r="12"/>')
        parts.append(f'<text class="badge-text" x="20" y="{y+14}" text-anchor="middle">{task["number"]}</text>')
        parts.append(f'<text class="label" x="42" y="{y+6}">{label}</text>')
        parts.append(f'<text class="owner" x="42" y="{y+22}">{owner}</text>')
        parts.append(f'<line class="separator" x1="0" y1="{y+row_height-6}" x2="{width}" y2="{y+row_height-6}"/>')
        parts.append(f'<rect class="bar" x="{x:.1f}" y="{y}" width="{bar_width:.1f}" height="23" fill="{color}">'
                     f'<title>{task["number"]} · {label} · {task["start"]:%d/%m/%Y} – {task["end"]:%d/%m/%Y} · {owner}</title>'
                     f'<animate attributeName="width" from="0" to="{bar_width:.1f}" dur="0.65s" '
                     f'begin="{index * 0.08:.2f}s" fill="freeze"/></rect>')
        parts.append(f'<text x="{x+6:.1f}" y="{y+16}" style="fill:white;font-size:11px;font-weight:700">{task["number"]}</text>')
    parts.append("</svg></div>")
    return "".join(parts)


def export_docx(project, plan):
    from io import BytesIO
    from docx import Document

    document = Document()
    document.add_heading(project.get("name") or "Plan de projet", 0)
    document.add_paragraph(project.get("objective") or "")
    if plan.get("methodology"):
        document.add_paragraph(f"Méthodologie : {plan['methodology']}")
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

