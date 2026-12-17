"""Création, affichage, ajustement et export de plans projet."""
from datetime import date, timedelta
import re
from uuid import uuid4
import altair as alt
import streamlit as st
from services import plan as plan_service, projects
from components.styles import inject_css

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
        "methodology":st.session_state["new_project_methodology"],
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

def _select_project(project_id):
    st.session_state["project_picker"]=str(project_id)

def _gantt_chart_rows(tasks):
    rows=[]
    for task in tasks:
        rows.append({
            "number": task["number"],
            "label": f"{task['number']} · {task['task']}",
            "task": task["task"],
            "owner": task["owner"],
            # Vega-Lite attend des dates ISO dans les données inline. Les objets
            # datetime.date deviennent sinon des objets {year, month, date} sans
            # être interprétés comme des valeurs temporelles par le navigateur.
            "start": task["start"].isoformat(),
            "end": task["end"].isoformat(),
            "end_exclusive": (task["end"] + timedelta(days=1)).isoformat(),
            "duration": task["duration"],
        })
    return rows

def _render_gantt(markdown):
    tasks=plan_service.parse_gantt_tasks(markdown)
    if not tasks:
        st.warning("Le planning ne contient aucune tâche datée à afficher.")
        return
    rows=_gantt_chart_rows(tasks)
    chart=(
        alt.Chart(alt.Data(values=rows))
        .mark_bar(cornerRadius=6, height=22)
        .encode(
            x=alt.X("start:T", title="Calendrier", axis=alt.Axis(format="%d/%m/%Y")),
            x2=alt.X2("end_exclusive:T"),
            y=alt.Y(
                "label:N", title=None,
                sort=alt.SortField(field="number", order="ascending"),
                axis=alt.Axis(labelLimit=420),
            ),
            color=alt.Color("number:N", legend=None, scale=alt.Scale(scheme="tableau10")),
            tooltip=[
                alt.Tooltip("number:N", title="N°"),
                alt.Tooltip("task:N", title="Tâche"),
                alt.Tooltip("owner:N", title="Responsable"),
                alt.Tooltip("start:T", title="Début", format="%d/%m/%Y"),
                alt.Tooltip("end:T", title="Fin", format="%d/%m/%Y"),
                alt.Tooltip("duration:N", title="Durée (jours)"),
            ],
        )
        .properties(height=max(150, min(600, len(rows) * 42)))
        .configure_view(stroke=None)
        .configure_axis(gridColor="#E6DDEE", domainColor="#E6DDEE")
    )
    st.altair_chart(chart, width="stretch", alt="Planning Gantt numéroté avec tâches, dates et responsables")

def render_projects(client,user):
    inject_css("projects")
    st.title("Gestion de votre projet")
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
            st.selectbox(
                "Méthodologie de gestion",
                list(plan_service.METHODOLOGY_GUIDANCE),
                key="new_project_methodology",
                help="La méthode choisie guidera les phases, les tâches, les jalons et le calendrier générés.",
            )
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
        _render_gantt(pending["plan"]["markdown"])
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
    selected_id=st.session_state["project_picker"]
    st.subheader("Mes projets")
    for row_start in range(0,len(project_list),2):
        columns=st.columns(2)
        for column, item in zip(columns,project_list[row_start:row_start+2]):
            item_id=str(item["id"])
            with column.container(border=True):
                st.markdown(f"**{item['name']}**")
                st.caption((item.get("objective") or "Objectif à préciser")[:150])
                st.caption(f"Début : {item.get('starts_on') or 'Non renseigné'} · {item.get('duration_days') or '—'} jours · {item.get('budget') or 0:,.0f} budget prévu")
                st.button(
                    "Projet sélectionné" if item_id==selected_id else "Ouvrir le projet",
                    key=f"open_project_{item_id}",
                    icon=":material/check:" if item_id==selected_id else ":material/arrow_forward:",
                    type="primary" if item_id==selected_id else "secondary",
                    width="stretch", on_click=_select_project, args=(item_id,),
                )
    project=by_id[selected_id]
    plan_data=project.get("plan") or {}
    if isinstance(plan_data, str):
        plan_data={"markdown": plan_data}
    # Rattrape les plans incomplets et crée un calendrier estimatif si absent.
    plan_data=plan_service.ensure_gantt(plan_data,project)
    st.divider()
    with st.container(border=True):
        st.header(project["name"])
        st.markdown(f"**Objectif :** {project.get('objective') or '—'}")
        if plan_data.get("methodology"):
            st.markdown(f"**Méthodologie :** {plan_data['methodology']}")
        st.markdown(f"**Début :** {project.get('starts_on') or '—'} · **Durée :** {project.get('duration_days') or '—'} jours · **Budget :** {project.get('budget') or 0:g}")
    if plan_data.get("markdown"):
        st.markdown(plan_service.markdown_without_gantt(plan_data["markdown"]))
    st.subheader("Diagramme de Gantt du projet")
    if plan_data.get("gantt_estimated"):
        st.caption("Diagramme estimatif réparti sur la durée du projet, à confirmer avec l'équipe.")
    _render_gantt(plan_data["markdown"])
    if plan_data.get("markdown"):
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
                        project_for_plan={**project,"methodology":plan_data.get("methodology","PM² (prédictif)")}
                        revised=plan_service.generate_plan(project_for_plan,current_plan=plan_data["markdown"],requested_change=change.strip())
                        projects.update_plan(client,user["id"],selected_id,revised)
                    st.success("Le plan a été mis à jour.")
                    st.rerun()
                except plan_service.PlanError as exc:
                    st.error(str(exc))
                except Exception as exc:
                    st.error(f"Impossible d’enregistrer le plan : {exc}")
    else:
        st.warning("Ce projet n'a pas encore de plan généré.")




