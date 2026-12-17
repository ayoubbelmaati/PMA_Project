"""Analyse et registre des risques par projet, protégés par Supabase RLS."""
import json
import re

from services.llm import generate_answer, LLMUnavailableError, NO_INFO_MESSAGE


class RiskError(Exception):
    pass


def is_missing_risk_table_error(error):
    """Reconnaît l'erreur PostgREST renvoyée avant l'installation de la migration."""
    code = getattr(error, "code", None)
    text = str(error).lower()
    return code in {"PGRST205", "42P01"} or (
        "project_risks" in text and ("schema cache" in text or "does not exist" in text)
    )


STATUS_LABELS = {
    "open": "Ouvert",
    "in_progress": "En cours",
    "mitigated": "Atténué",
    "resolved": "Résolu",
    "accepted": "Accepté",
}
STATUS_VALUES = tuple(STATUS_LABELS)
CATEGORIES = ("Technique", "Sécurité", "Budget", "Planning", "Ressources", "Qualité", "Conformité", "Dépendance", "Autre")


def criticality(probability, impact):
    return int(probability) * int(impact)


def criticality_label(score):
    score = int(score)
    if score >= 6:
        return "Critique"
    if score >= 3:
        return "Modéré"
    return "Faible"


def _rating(value):
    if isinstance(value, int) and value in (1, 2, 3):
        return value
    text = str(value).strip().casefold()
    labels = {
        "faible": 1, "low": 1, "rare": 1, "rarement": 1,
        "moyen": 2, "moyenne": 2, "medium": 2, "modéré": 2, "moderee": 2,
        "élevé": 3, "eleve": 3, "élevée": 3, "high": 3, "fort": 3, "forte": 3,
    }
    if text in labels:
        return labels[text]
    try:
        number = int(text)
    except ValueError as exc:
        raise RiskError(f"Niveau de probabilité ou d'impact invalide : {value}") from exc
    if number not in (1, 2, 3):
        raise RiskError("La probabilité et l'impact doivent être notés de 1 à 3.")
    return number


def normalize_risk(item, source="ai"):
    probability = _rating(item.get("probability", item.get("probabilite")))
    impact = _rating(item.get("impact"))
    title = str(item.get("title", item.get("name", ""))).strip()
    description = str(item.get("description", "")).strip()
    if not title or not description:
        raise RiskError("Chaque risque doit avoir un nom et une description.")
    category = str(item.get("category", "Autre")).strip()
    if category not in CATEGORIES:
        category = "Autre"
    return {
        "title": title[:180],
        "description": description[:4000],
        "category": category,
        "probability": probability,
        "impact": impact,
        "criticality": criticality(probability, impact),
        "preventive_actions": str(item.get("preventive_actions", item.get("prevention", ""))).strip()[:4000],
        "corrective_actions": str(item.get("corrective_actions", item.get("mitigation", ""))).strip()[:4000],
        "owner": str(item.get("owner", item.get("responsable", "À définir"))).strip()[:180] or "À définir",
        "status": item.get("status", "open") if item.get("status", "open") in STATUS_VALUES else "open",
        "source": source,
    }


def _project_facts(project):
    plan = project.get("plan") or {}
    return {
        "nom": project.get("name"),
        "objectif": project.get("objective"),
        "contexte": project.get("context"),
        "méthodologie": plan.get("methodology"),
        "date_de_début": project.get("starts_on"),
        "durée_jours": project.get("duration_days"),
        "budget_prévu": project.get("budget"),
        "équipe_et_rôles": project.get("team") or [],
        "livrables": project.get("deliverables") or [],
        "contraintes": project.get("constraints"),
        "risques_déjà_signalés": project.get("risks") or [],
        "plan_et_planning": plan.get("markdown", ""),
    }


def _extract_json(answer):
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", answer.strip(), flags=re.IGNORECASE)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end < start:
        raise RiskError("Gemini n'a pas retourné une liste de risques structurée. Relance l'analyse.")
    try:
        return json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError as exc:
        raise RiskError("La réponse d'analyse des risques est illisible. Relance l'analyse.") from exc


def analyze_project(project, existing_risks=None):
    context = json.dumps(_project_facts(project), ensure_ascii=False, default=str)
    existing = [risk.get("title") for risk in (existing_risks or [])]
    prompt = f"""
Analyse les risques de ce projet en utilisant uniquement les faits ci-dessous. Les risques sont des événements possibles, pas des faits établis : formule-les comme tels et indique les hypothèses à valider.
Évite les doublons avec les risques déjà enregistrés : {json.dumps(existing, ensure_ascii=False)}.
Retourne uniquement un objet JSON valide de la forme {{"risks":[...]}} avec au maximum 10 risques pertinents.
Chaque risque contient : title, description, category, probability, impact, preventive_actions, corrective_actions, owner.
probability et impact sont des entiers de 1 (faible) à 3 (élevé). category appartient à : {", ".join(CATEGORIES)}.
Les responsables doivent provenir de l'équipe fournie ; s'il n'y a pas de responsable évident, utilise "À définir".
Ne transforme pas un risque en certitude et ne crée pas de budget, date, personne ou contrainte absents des faits.
"""
    try:
        answer = generate_answer(prompt, context)
    except LLMUnavailableError as exc:
        raise RiskError("Gemini est temporairement indisponible. Réessaie l'analyse.") from exc
    if answer.strip().startswith(NO_INFO_MESSAGE[:40]):
        raise RiskError("Le projet ne contient pas assez d'informations pour analyser ses risques.")
    result = _extract_json(answer)
    raw_risks = result.get("risks") if isinstance(result, dict) else None
    if not isinstance(raw_risks, list):
        raise RiskError("La réponse de Gemini ne contient pas de liste de risques valide.")
    normalized = []
    for item in raw_risks[:10]:
        if not isinstance(item, dict):
            continue
        try:
            normalized.append(normalize_risk(item))
        except RiskError:
            continue
    if not normalized:
        raise RiskError("Aucun risque exploitable n'a été proposé.")
    return normalized


def list_project_risks(client, user_id, project_id):
    response = (
        client.table("project_risks").select("*")
        .eq("user_id", user_id).eq("project_id", project_id)
        .order("created_at", desc=True).execute()
    )
    return response.data or []


def list_user_risks(client, user_id):
    response = (
        client.table("project_risks").select("id,project_id,title,category,probability,impact,criticality,status,created_at")
        .eq("user_id", user_id).order("created_at", desc=True).execute()
    )
    return response.data or []


def create_risks(client, user_id, project_id, items):
    rows = []
    for item in items:
        risk = normalize_risk(item, source=item.get("source", "manual"))
        risk.pop("criticality", None)  # valeur générée par PostgreSQL
        rows.append({**risk, "user_id": user_id, "project_id": project_id})
    response = client.table("project_risks").insert(rows).select("*").execute()
    return response.data or rows


def update_risk(client, user_id, project_id, risk_id, item):
    risk = normalize_risk(item, source=item.get("source", "manual"))
    risk.pop("criticality", None)  # valeur générée par PostgreSQL
    response = (
        client.table("project_risks").update(risk)
        .eq("id", risk_id).eq("project_id", project_id).eq("user_id", user_id)
        .select("*").execute()
    )
    if not response.data:
        raise RiskError("Ce risque n'existe plus ou n'appartient pas à ce compte.")
    return response.data[0]


def delete_risk(client, user_id, project_id, risk_id):
    response = (
        client.table("project_risks").delete()
        .eq("id", risk_id).eq("project_id", project_id).eq("user_id", user_id)
        .select("id").execute()
    )
    return bool(response.data)
