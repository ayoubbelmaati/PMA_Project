"""Calculs Analytics à partir des champs réellement persistés."""
from datetime import date, timedelta


def _risk_score(risk):
    value = risk.get("criticality")
    if value is not None:
        return int(value)
    return int(risk.get("probability", 0)) * int(risk.get("impact", 0))


def planned_end(project):
    raw_start = project.get("starts_on")
    duration = project.get("duration_days")
    if not raw_start or not duration:
        return None
    try:
        starts = date.fromisoformat(str(raw_start)[:10])
        return starts + timedelta(days=max(1, int(duration)) - 1)
    except (TypeError, ValueError):
        return None


def filter_projects(projects, project_id=None, period_start=None, period_end=None):
    selected = []
    missing_dates = 0
    for project in projects:
        if project_id and str(project.get("id")) != str(project_id):
            continue
        starts_raw = project.get("starts_on")
        try:
            starts = date.fromisoformat(str(starts_raw)[:10])
        except (TypeError, ValueError):
            missing_dates += 1
            if period_start is None and period_end is None:
                selected.append(project)
            continue
        ends = planned_end(project) or starts
        if period_start and ends < period_start:
            continue
        if period_end and starts > period_end:
            continue
        selected.append(project)
    return selected, missing_dates


def summarize(projects, risks):
    budgets = []
    for project in projects:
        value = project.get("budget")
        if value is None:
            continue
        try:
            budgets.append(float(value))
        except (TypeError, ValueError):
            continue
    active_critical = [
        risk for risk in risks
        if risk.get("status") != "resolved"
        and _risk_score(risk) >= 6
    ]
    return {
        "project_count": len(projects),
        "budget_planned": sum(budgets),
        "budget_recorded_count": len(budgets),
        "risk_count": len(risks),
        "critical_open_risks": len(active_critical),
        "risk_levels": {
            "Faible": sum(1 for risk in risks if _risk_score(risk) <= 2),
            "Modéré": sum(1 for risk in risks if 3 <= _risk_score(risk) <= 4),
            "Critique": sum(1 for risk in risks if _risk_score(risk) >= 6),
        },
    }
