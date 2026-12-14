"""Création, affichage, ajustement et export de plans projet."""
from datetime import date
import re
from uuid import uuid4
import streamlit as st
import streamlit.components.v1 as components
from services import plan as plan_service, projects

def _lines(value):
    return [line.strip() for line in value.splitlines() if line.strip()]

def _team(value):
    result=[]
    for line in _lines(value):
        if "|" in line:
            name,role=line.split("|",1)
        elif "—" in line:
            name,role=line.split("—",1)
        else:
            name,role=line,"Rôle à préciser"
        result.append({"name":name.strip(),"role":role.strip()})
    return result

def _project_from_form():
    return {
        "name":st.session_state["new_project_name"].strip(),
        "objective":st.session_state["new_project_objective"].strip(),
        "context":st.session_state["new_project_context"].strip(),
        "starts_on":st.session_state["new_project_start"].isoformat(),
        "duration_days":int(st.session_state["new_project_duration"]),
        "budget":float(st.session_state["new_project_budget"]),
        "team":_team(st.session_state["new_project_team"]),
        "deliverables":_lines(st.session_state["new_project_deliverables"]),
        "constraints":st.session_state["new_project_constraints"].strip(),
        "risks":_lines(st.session_state["new_project_risks"]),
    }

def _discuss(project_id,name):
    st.session_state["project_id_for_chat"]=project_id
    st.session_state["workspace_page"]="Chat"
    st.session_state["pending"]=f"Je veux discuter et améliorer le plan du projet « {name} ». Propose des pistes d’amélioration."

def render_projects(client,user):
    st.title("Projets")
    st.caption("Crée un projet, génère son plan à partir des documents PM² et conserve les ajustements dans ton compte.")
    try:
        project_list = projects.list_projects(client,user["id"])
    except Exception as exc:
        project_list = []
        st.error(f"Supabase ne répond pas pour charger les projets : {exc}")
    with st.expander("Nouveau projet",expanded=not bool(project_list)):
        with st.form("new_project_form"):
            st.text_input("Nom du projet",key="new_project_name")
            st.text_area("Objectif",key="new_project_objective")
            st.text_area("Contexte",key="new_project_context")
            col_a,col_b,col_c=st.columns(3)
            col_a.date_input("Date de début",value=date.today(),key="new_project_start")
            col_b.number_input("Durée (jours)",min_value=1,value=30,key="new_project_duration")
            col_c.number_input("Budget",min_value=0.0,value=0.0,step=100.0,key="new_project_budget")
            st.text_area("Équipe et rôles (une personne par ligne : Nom | rôle)",key="new_project_team")
            st.text_area("Livrables (un par ligne)",key="new_project_deliverables")
            st.text_area("Contraintes",key="new_project_constraints")
            st.text_area("Risques déjà identifiés (un par ligne)",key="new_project_risks")
            submitted=st.form_submit_button("Générer le plan",type="primary",width="stretch")
        if submitted:
            plan_generated=False
            try:
                data=_project_from_form()
                if not data["name"] or not data["objective"]:
                    st.error("Renseigne au minimum le nom et l’objectif.")
                else:
                    with st.spinner("Recherche dans les documents et génération du plan…"):
                        plan_data=plan_service.generate_plan(data)
                        plan_generated=True
                        data["plan"]=plan_data
                        data["id"]=str(uuid4())
                        st.session_state["pending_project_save"] = data
                        saved=projects.create_project(client,user["id"],data)
                    st.session_state.pop("pending_project_save",None)
                    st.session_state["project_picker"]=saved["id"]
                    st.success("Projet enregistré avec son plan.")
                    st.rerun()
            except plan_service.PlanError as exc:
                st.error(str(exc))
            except Exception as exc:
                if plan_generated:
                    st.error(f"Le plan a été généré, mais Supabase n'a pas confirmé son enregistrement : {exc}")
                    st.info("Le plan reste conservé dans cette session. Réessaie l'enregistrement sans relancer la génération.")
                else:
                    st.error(f"La génération du plan a échoué : {exc}")

    pending = st.session_state.get("pending_project_save")
    if pending:
        st.subheader(pending["name"])
        st.markdown(plan_service.markdown_without_gantt(pending["plan"]["markdown"]))
        st.subheader("Planning du projet")
        pending_tasks = plan_service.parse_gantt_tasks(pending["plan"]["markdown"])
        components.html(
            plan_service.gantt_svg(pending["plan"]["markdown"]),
            height=max(300, 102 + 38 * len(pending_tasks)),
            scrolling=True,
        )
        if st.button("Réessayer l'enregistrement du projet", key="retry_project_save"):
            try:
                with st.spinner("Vérification et enregistrement dans Supabase…"):
                    saved = projects.get_project(client,user["id"],pending["id"])
                    if saved is None:
                        saved = projects.create_project(client,user["id"],pending)
                st.session_state.pop("pending_project_save",None)
                st.session_state["project_picker"]=saved["id"]
                st.success("Projet enregistré avec son plan.")
                st.rerun()
            except Exception as exc:
                st.error(f"Supabase ne répond toujours pas. Le plan est gardé en session : {exc}")
        return

    if not project_list:
        st.info("Aucun projet enregistré pour le moment.")
        return
    by_id={str(item["id"]):item for item in project_list}
    selected_key=st.session_state.get("project_picker")
    if selected_key not in by_id:
        st.session_state["project_picker"]=str(project_list[0]["id"])
    selected_id=st.selectbox("Projet enregistré",list(by_id),format_func=lambda key:by_id[key]["name"],key="project_picker")
    project=by_id[selected_id]
    plan_data=project.get("plan") or {}
    if plan_data.get("markdown"):
        # Rattrape les plans déjà enregistrés sans tableau Gantt et garantit
        # qu'un diagramme est affiché sans relancer le modèle.
        plan_data=plan_service.ensure_gantt(plan_data,project)
    st.divider()
    st.header(project["name"])
    st.markdown(f"**Objectif :** {project.get('objective') or '—'}")
    st.markdown(f"**Début :** {project.get('starts_on') or '—'} · **Durée :** {project.get('duration_days') or '—'} jours · **Budget :** {project.get('budget') or 0:g}")
    if plan_data.get("markdown"):
        gantt_chart = plan_service.gantt_svg(plan_data["markdown"])
        st.markdown(plan_service.markdown_without_gantt(plan_data["markdown"]))
        st.subheader("Planning du projet")
        if plan_data.get("gantt_estimated"):
            st.caption("Diagramme estimatif réparti sur la durée du projet, à confirmer avec l’équipe.")
        if gantt_chart:
            tasks = plan_service.parse_gantt_tasks(plan_data["markdown"])
            components.html(gantt_chart, height=max(300, 102 + 38 * len(tasks)), scrolling=True)
        else:
            st.warning("Impossible de tracer le planning à partir des données du projet.")
        if plan_data.get("sources"):
            st.caption("Sources : " + " · ".join(plan_data["sources"]))
        from services.plan import export_docx
        st.download_button("Télécharger le plan Word",data=export_docx(project,plan_data),
                           file_name="plan-" + re.sub(r"[^a-zA-Z0-9_-]+", "-", project["name"]).strip("-")[:40] + ".docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           width="content")
        st.button("Discuter de ce plan dans le chat",key=f"discuss_{selected_id}",
                  on_click=_discuss,args=(selected_id,project["name"]))
        with st.form(f"adjust_plan_{selected_id}"):
            change=st.text_area("Demander une modification du plan")
            adjust=st.form_submit_button("Mettre à jour le plan",width="stretch")
        if adjust:
            if not change.strip():
                st.error("Décris la modification souhaitée.")
            else:
                try:
                    with st.spinner("Mise à jour du plan à partir des documents PM²…"):
                        revised=plan_service.generate_plan(project,current_plan=plan_data["markdown"],requested_change=change.strip())
                        projects.update_plan(client,user["id"],selected_id,revised)
                    st.success("Le plan a été mis à jour.")
                    st.rerun()
                except plan_service.PlanError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Impossible d’enregistrer le plan : {exc}")
    else:
        st.warning("Ce projet n'a pas encore de plan généré.")




