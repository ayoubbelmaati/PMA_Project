"""Tableau Analytics fondé uniquement sur les données Supabase disponibles."""
from datetime import date

import streamlit as st

from components.styles import inject_css
from services import analytics as analytics_service, projects, risk_manager


def _planned_budget(project):
    try:
        return float(project["budget"]) if project.get("budget") is not None else None
    except (TypeError, ValueError):
        return None


def render_analytics(client, user):
    inject_css("analytics")
    st.title("Analytics & KPI")
    st.caption("Indicateurs calculés à partir des projets et risques enregistrés dans Supabase.")
    try:
        all_projects = projects.list_analytics_projects(client, user["id"])
    except Exception as exc:
        st.error(f"Impossible de charger les données Analytics : {exc}")
        return
    risk_table_missing = False
    try:
        all_risks = risk_manager.list_user_risks(client, user["id"])
    except Exception as exc:
        if not risk_manager.is_missing_risk_table_error(exc):
            st.error(f"Impossible de charger les risques Analytics : {exc}")
            return
        all_risks = []
        risk_table_missing = True
        st.warning("Le registre des risques n'est pas encore installé dans Supabase. Les indicateurs de projets restent disponibles, mais les KPI de risques apparaîtront après la migration.")
        st.code("supabase_sql/project_risks.sql", language="text")
        st.caption("Dans Supabase : SQL Editor → exécute le fichier ci-dessus, puis actualise l'application.")

    dated_starts = []
    dated_ends = []
    for project in all_projects:
        try:
            start = date.fromisoformat(str(project.get("starts_on"))[:10])
        except (TypeError, ValueError):
            continue
        dated_starts.append(start)
        dated_ends.append(analytics_service.planned_end(project) or start)
    default_start = min(dated_starts) if dated_starts else date.today()
    default_end = max(dated_ends) if dated_ends else date.today()

    with st.container(border=True):
        col_project, col_period = st.columns([1, 2], vertical_alignment="bottom")
        options = ["Tous les projets", *[str(item["id"]) for item in all_projects]]
        selected = col_project.selectbox(
            "Projet", options,
            format_func=lambda value: "Tous les projets" if value == "Tous les projets" else next(
                (item["name"] for item in all_projects if str(item["id"]) == value), "Projet"
            ),
            key="analytics_project_filter",
        )
        period = col_period.date_input(
            "Période planifiée", value=(default_start, default_end), key="analytics_period_filter",
        )
    if isinstance(period, (tuple, list)) and len(period) == 2:
        period_start, period_end = period
    elif period:
        period_start = period_end = period
    else:
        period_start = period_end = None
    if period_start and period_end and period_start > period_end:
        st.warning("La date de début doit précéder la date de fin.")
        return

    selected_id = None if selected == "Tous les projets" else selected
    filtered_projects, missing_dates = analytics_service.filter_projects(
        all_projects, selected_id, period_start, period_end,
    )
    project_ids = {str(item["id"]) for item in filtered_projects}
    filtered_risks = [risk for risk in all_risks if str(risk["project_id"]) in project_ids]
    summary = analytics_service.summarize(filtered_projects, filtered_risks)
    if missing_dates:
        st.caption(f"{missing_dates} projet(s) sans date de début ne peuvent pas être filtrés par période.")

    st.subheader("Indicateurs généraux")
    row_a = st.columns(4)
    row_a[0].metric("Projets", summary["project_count"], border=True)
    row_a[1].metric("Projets actifs", "N/D", border=True, help="Le statut du projet n'est pas enregistré dans Supabase.")
    row_a[2].metric("Projets terminés", "N/D", border=True, help="Aucun statut de clôture n'est enregistré.")
    row_a[3].metric("Projets en retard", "N/D", border=True, help="L'application ne stocke pas de statut réel ni de date de fin réelle.")
    row_b = st.columns(4)
    row_b[0].metric("Avancement moyen", "N/D", border=True, help="Aucun pourcentage d'avancement réel n'est stocké.")
    row_b[1].metric("Budget planifié · valeur saisie", f"{summary['budget_planned']:,.2f}", border=True)
    row_b[2].metric("Budget consommé", "N/D", border=True, help="Aucune dépense réelle n'est enregistrée.")
    row_b[3].metric(
        "Risques critiques ouverts", "N/D" if risk_table_missing else summary["critical_open_risks"],
        border=True, help="Installe project_risks.sql dans Supabase." if risk_table_missing else None,
    )
    st.caption(f"Budget planifié calculé à partir de {summary['budget_recorded_count']} projet(s) filtré(s).")

    st.divider()
    st.subheader("Performances disponibles")
    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("**Budget prévu par projet · unité saisie**")
        budget_rows = [
            (item["name"], _planned_budget(item)) for item in filtered_projects
            if _planned_budget(item) is not None
        ]
        if budget_rows:
            st.bar_chart(
                {"Projet": [row[0] for row in budget_rows], "Budget prévu": [row[1] for row in budget_rows]},
                x="Projet", y="Budget prévu", alt="Budget prévu enregistré par projet",
            )
        else:
            st.info("Aucun budget enregistré pour la sélection.")
    with right.container(border=True):
        st.markdown("**Durée planifiée par projet**")
        duration_rows = [
            (item["name"], int(item["duration_days"])) for item in filtered_projects
            if item.get("duration_days") is not None
        ]
        if duration_rows:
            st.bar_chart(
                {"Projet": [row[0] for row in duration_rows], "Durée (jours)": [row[1] for row in duration_rows]},
                x="Projet", y="Durée (jours)", alt="Durée planifiée enregistrée par projet",
            )
        else:
            st.info("Aucune durée planifiée enregistrée pour la sélection.")

    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown("**Risques par criticité**")
        levels = summary["risk_levels"]
        if summary["risk_count"]:
            st.bar_chart(
                {"Criticité": list(levels), "Nombre de risques": list(levels.values())},
                x="Criticité", y="Nombre de risques", alt="Nombre de risques par niveau de criticité",
            )
        elif risk_table_missing:
            st.info("Installe project_risks.sql dans Supabase pour afficher les risques.")
        else:
            st.info("Aucun risque enregistré pour la sélection.")
    with right.container(border=True):
        st.markdown("**Tâches et avancement réel**")
        st.info("Les plans contiennent un calendrier prévisionnel, mais l'application ne stocke pas encore les états réels des tâches ni les pourcentages d'avancement. Ces indicateurs ne sont donc pas calculés.")

    st.subheader("Indicateurs non disponibles")
    st.caption("Statut actif/terminé/en retard, tâches terminées ou en retard, avancement prévu/réel, dépenses consommées et répartition par statut : ces champs ne sont pas présents dans les données actuelles.")
