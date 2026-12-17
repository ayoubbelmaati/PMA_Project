"""Interface du registre des risques par projet."""
import streamlit as st

from components.styles import inject_css
from services import projects, risk_manager as risk_service


def _rating_label(value):
    return {1: "Faible (1)", 2: "Moyen (2)", 3: "Élevé (3)"}[int(value)]


def _render_matrix(risks):
    st.subheader("Matrice probabilité × impact")
    st.caption("Criticité = probabilité × impact. Faible : 1–2 · Modéré : 3–4 · Critique : 6–9.")
    st.write("**Probabilité ↓ · Impact →**")
    header = st.columns(3)
    for column, impact in zip(header, (1, 2, 3)):
        column.markdown(f"**{_rating_label(impact)}**")
    for probability in (3, 2, 1):
        columns = st.columns(3)
        for impact, column in zip((1, 2, 3), columns):
            cell = [
                risk for risk in risks
                if int(risk["probability"]) == probability and int(risk["impact"]) == impact
            ]
            score = probability * impact
            level = risk_service.criticality_label(score)
            with column.container(border=True):
                st.caption(f"{_rating_label(probability)} × {_rating_label(impact)} · {level}")
                st.metric("Risques", len(cell))
                for risk in cell[:4]:
                    st.caption(f"• {risk['title']}")
                if len(cell) > 4:
                    st.caption(f"+ {len(cell) - 4} autres")


def _render_candidates(client, user_id, project_id, state):
    candidates = state["items"]
    st.subheader("Analyse proposée par Gemini")
    st.info("Relis et modifie les propositions. Seuls les risques cochés seront enregistrés.")
    for index, risk in enumerate(candidates):
        prefix = f"risk_candidate_{project_id}_{index}"
        with st.container(border=True):
            st.checkbox("Valider ce risque", key=f"{prefix}_selected")
            st.text_input("Nom", value=risk["title"], key=f"{prefix}_title")
            st.text_area("Description", value=risk["description"], key=f"{prefix}_description")
            left, right, owner_col = st.columns(3)
            left.selectbox(
                "Catégorie", risk_service.CATEGORIES,
                index=risk_service.CATEGORIES.index(risk["category"]), key=f"{prefix}_category",
            )
            right.selectbox(
                "Probabilité", (1, 2, 3), index=risk["probability"] - 1,
                format_func=_rating_label, key=f"{prefix}_probability",
            )
            owner_col.selectbox(
                "Impact", (1, 2, 3), index=risk["impact"] - 1,
                format_func=_rating_label, key=f"{prefix}_impact",
            )
            st.text_area("Actions préventives", value=risk["preventive_actions"], key=f"{prefix}_prevent")
            st.text_area("Actions correctives", value=risk["corrective_actions"], key=f"{prefix}_correct")
            st.text_input("Responsable", value=risk["owner"], key=f"{prefix}_owner")
            st.caption(f"Criticité calculée : {risk_service.criticality_label(risk_service.criticality(risk['probability'], risk['impact']))}")

    if st.button("Enregistrer les risques validés", key=f"save_candidates_{project_id}", type="primary"):
        selected = []
        for index in range(len(candidates)):
            prefix = f"risk_candidate_{project_id}_{index}"
            if st.session_state.get(f"{prefix}_selected"):
                selected.append({
                    "title": st.session_state.get(f"{prefix}_title", ""),
                    "description": st.session_state.get(f"{prefix}_description", ""),
                    "category": st.session_state.get(f"{prefix}_category", "Autre"),
                    "probability": st.session_state.get(f"{prefix}_probability", 1),
                    "impact": st.session_state.get(f"{prefix}_impact", 1),
                    "preventive_actions": st.session_state.get(f"{prefix}_prevent", ""),
                    "corrective_actions": st.session_state.get(f"{prefix}_correct", ""),
                    "owner": st.session_state.get(f"{prefix}_owner", "À définir"),
                    "source": "ai",
                })
        if not selected:
            st.warning("Coche au moins un risque à enregistrer.")
        else:
            try:
                with st.spinner("Enregistrement des risques dans Supabase…"):
                    risk_service.create_risks(client, user_id, project_id, selected)
                st.session_state.pop("risk_candidates", None)
                st.success(f"{len(selected)} risque(s) ajouté(s) au projet.")
                st.rerun()
            except Exception as exc:
                st.error(f"Impossible d'enregistrer les risques : {exc}")


def _render_manual_form(client, user_id, project_id):
    with st.expander("Ajouter un risque manuellement"):
        with st.form(f"manual_risk_{project_id}"):
            title = st.text_input("Nom du risque", max_chars=180)
            description = st.text_area("Description")
            category = st.selectbox("Catégorie", risk_service.CATEGORIES)
            col_a, col_b = st.columns(2)
            probability = col_a.selectbox("Probabilité", (1, 2, 3), format_func=_rating_label)
            impact = col_b.selectbox("Impact", (1, 2, 3), format_func=_rating_label)
            preventive = st.text_area("Actions préventives")
            corrective = st.text_area("Actions correctives")
            owner = st.text_input("Responsable", value="À définir")
            submitted = st.form_submit_button("Ajouter au registre", type="primary", width="stretch")
        if submitted:
            try:
                risk_service.create_risks(client, user_id, project_id, [{
                    "title": title, "description": description, "category": category,
                    "probability": probability, "impact": impact,
                    "preventive_actions": preventive, "corrective_actions": corrective,
                    "owner": owner, "source": "manual",
                }])
                st.success("Risque ajouté.")
                st.rerun()
            except risk_service.RiskError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Impossible d'ajouter le risque : {exc}")


def _render_risk_list(client, user_id, project_id, risks):
    st.subheader("Registre des risques")
    if not risks:
        st.info("Aucun risque enregistré pour ce projet.")
        return
    open_risks = [risk for risk in risks if risk["status"] != "resolved"]
    critical = [risk for risk in open_risks if int(risk["criticality"]) >= 6]
    resolved = [risk for risk in risks if risk["status"] == "resolved"]
    cols = st.columns(3)
    cols[0].metric("Risques ouverts", len(open_risks), border=True)
    cols[1].metric("Critiques à suivre", len(critical), border=True)
    cols[2].metric("Résolus", len(resolved), border=True)
    status_filter = st.multiselect(
        "Filtrer par statut", risk_service.STATUS_VALUES, default=list(risk_service.STATUS_VALUES),
        format_func=lambda value: risk_service.STATUS_LABELS[value],
        key=f"risk_status_filter_{project_id}",
    )
    allowed = set(status_filter)
    for risk in risks:
        if risk["status"] not in allowed:
            continue
        level = risk_service.criticality_label(risk["criticality"])
        title = f"{risk['title']} · {level} ({risk['criticality']}/9) · {risk_service.STATUS_LABELS.get(risk['status'], risk['status'])}"
        with st.expander(title):
            with st.form(f"edit_risk_{risk['id']}"):
                name = st.text_input("Nom", value=risk["title"], key=f"risk_name_{risk['id']}")
                description = st.text_area("Description", value=risk["description"], key=f"risk_desc_{risk['id']}")
                col_a, col_b, col_c = st.columns(3)
                category = col_a.selectbox(
                    "Catégorie", risk_service.CATEGORIES,
                    index=risk_service.CATEGORIES.index(risk["category"]), key=f"risk_cat_{risk['id']}",
                )
                probability = col_b.selectbox(
                    "Probabilité", (1, 2, 3), index=int(risk["probability"]) - 1,
                    format_func=_rating_label, key=f"risk_prob_{risk['id']}",
                )
                impact = col_c.selectbox(
                    "Impact", (1, 2, 3), index=int(risk["impact"]) - 1,
                    format_func=_rating_label, key=f"risk_impact_{risk['id']}",
                )
                preventive = st.text_area("Actions préventives", value=risk["preventive_actions"], key=f"risk_prev_{risk['id']}")
                corrective = st.text_area("Actions correctives", value=risk["corrective_actions"], key=f"risk_corr_{risk['id']}")
                owner = st.text_input("Responsable", value=risk["owner"], key=f"risk_owner_{risk['id']}")
                status = st.selectbox(
                    "Statut", risk_service.STATUS_VALUES,
                    index=risk_service.STATUS_VALUES.index(risk["status"]),
                    format_func=lambda value: risk_service.STATUS_LABELS[value], key=f"risk_status_{risk['id']}",
                )
                save = st.form_submit_button("Enregistrer les modifications")
            if save:
                try:
                    risk_service.update_risk(client, user_id, project_id, risk["id"], {
                        "title": name, "description": description, "category": category,
                        "probability": probability, "impact": impact,
                        "preventive_actions": preventive, "corrective_actions": corrective,
                        "owner": owner, "status": status, "source": risk["source"],
                    })
                    st.success("Risque mis à jour.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Impossible de modifier le risque : {exc}")
            if st.button("Supprimer ce risque", key=f"delete_risk_{risk['id']}", icon=":material/delete:"):
                try:
                    risk_service.delete_risk(client, user_id, project_id, risk["id"])
                    st.success("Risque supprimé.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Impossible de supprimer le risque : {exc}")


def render_risk_manager(client, user):
    inject_css("risk")
    st.title("Risk Manager")
    st.caption("Analyse, vérifie et suis les risques associés à tes projets.")
    try:
        project_list = projects.list_projects(client, user["id"])
    except Exception as exc:
        st.error(f"Impossible de charger les projets depuis Supabase : {exc}")
        return
    if not project_list:
        st.info("Crée d'abord un projet pour ouvrir son registre des risques.")
        return

    by_id = {str(item["id"]): item for item in project_list}
    selected_id = st.selectbox(
        "Projet", list(by_id),
        format_func=lambda key: by_id[key]["name"], key="risk_project_picker",
    )
    project = by_id[selected_id]
    with st.container(border=True):
        st.markdown(f"**Objectif :** {project.get('objective') or 'Non renseigné'}")
        st.markdown(f"**Budget prévu :** {project.get('budget') or 0:,.2f}")
        st.markdown(f"**Durée :** {project.get('duration_days') or 'Non renseignée'} jours · **Équipe :** {len(project.get('team') or [])} personne(s)")

    try:
        risks = risk_service.list_project_risks(client, user["id"], selected_id)
    except Exception as exc:
        if risk_service.is_missing_risk_table_error(exc):
            st.warning("Le registre des risques n'est pas encore créé dans Supabase.")
            st.markdown("Pour l'activer, ouvre le **SQL Editor** de Supabase, exécute le fichier ci-dessous, puis recharge cette page.")
            st.code("supabase_sql/project_risks.sql", language="text")
            st.info("La migration crée la table et ses règles RLS pour que chaque compte ne voie que les risques de ses projets.")
            return
        st.error(f"Impossible de charger le registre : {exc}")
        return

    if st.button("Analyser les risques avec Gemini", type="primary", icon=":material/auto_awesome:"):
        try:
            with st.spinner("Gemini analyse les objectifs, le budget, l'équipe, les livrables et le planning…"):
                candidates = risk_service.analyze_project(project, risks)
            st.session_state["risk_candidates"] = {"project_id": selected_id, "items": candidates}
            st.success(f"{len(candidates)} proposition(s) générée(s). Vérifie-les avant tout enregistrement.")
        except risk_service.RiskError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"L'analyse des risques a échoué : {exc}")

    candidate_state = st.session_state.get("risk_candidates")
    if candidate_state and candidate_state.get("project_id") == selected_id:
        _render_candidates(client, user["id"], selected_id, candidate_state)

    _render_matrix(risks)
    _render_manual_form(client, user["id"], selected_id)
    _render_risk_list(client, user["id"], selected_id, risks)
