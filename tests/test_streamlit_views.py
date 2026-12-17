import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from components.analytics import render_analytics
from components.chat import render_chat
from components.projects import _gantt_chart_rows, render_projects
from components.risk_manager import render_risk_manager
from components.navigation import render_navigation


USER = {"id": "user-1", "email": "student@ece.fr", "user_metadata": {}}
PROJECT = {
    "id": "project-1",
    "name": "Migration cloud",
    "objective": "Migrer les services de la PME.",
    "context": "Équipe de six personnes.",
    "starts_on": "2026-03-01",
    "duration_days": 30,
    "budget": 25000,
    "team": [],
    "deliverables": [],
    "constraints": "Pas d'interruption majeure.",
    "risks": [],
    "plan": {"markdown": "Plan d'exemple", "methodology": "Cycle en V"},
}


def _chat_view():
    render_chat()


def _projects_view():
    render_projects(object(), USER)


def _risk_view():
    render_risk_manager(object(), USER)


def _analytics_view():
    render_analytics(object(), USER)


def _navigation_view():
    render_navigation()


class StreamlitViewTests(unittest.TestCase):
    def _run(self, view_name):
        script = f"from tests.test_streamlit_views import {view_name}\n{view_name}()"
        app = AppTest.from_string(script, default_timeout=10).run()
        self.assertEqual(len(app.exception), 0, [item.message for item in app.exception])
        return app

    def test_chat_renders_without_touching_generation_or_database(self):
        with (
            patch("components.chat.sessions.current_user", return_value=USER),
            patch("components.chat.sessions.current_client", return_value=object()),
            patch("components.chat.history.list_conversations", return_value=[]),
            patch("components.chat.history.get_messages", return_value=[]),
            patch("components.chat.jobs.is_running", return_value=False),
        ):
            app = self._run("_chat_view")
        self.assertTrue(any("Bonjour" in element.value for element in app.markdown if hasattr(element, "value")))
        self.assertTrue(any(button.label == "Nouvelle conversation" for button in app.button))
        self.assertFalse(any(button.key.startswith("sg_") for button in app.button))

    def test_sidebar_has_requested_navigation_order(self):
        app = self._run("_navigation_view")
        nav_labels = [button.label for button in app.button if button.key.startswith("nav_")]
        self.assertEqual(nav_labels, ["AI Copilot Chat", "Gestion de votre projet", "Risk Manager", "Analytics & KPI"])

    def test_application_loads_login_gate_without_network_access(self):
        app = AppTest.from_file("../app.py", default_timeout=10)
        app.session_state["auth_logged_out"] = True
        app.run()
        self.assertEqual(len(app.exception), 0, [item.message for item in app.exception])

    def test_projects_page_renders_form_and_empty_state(self):
        with patch("components.projects.projects.list_projects", return_value=[]):
            app = self._run("_projects_view")
        self.assertTrue(any(widget.label == "Méthodologie de gestion" for widget in app.selectbox))
        self.assertTrue(any("Aucun projet enregistré" in element.value for element in app.info))

    def test_project_page_always_renders_a_gantt_even_for_an_incomplete_plan(self):
        with patch("components.projects.projects.list_projects", return_value=[PROJECT]):
            app = self._run("_projects_view")
        self.assertTrue(any("Diagramme de Gantt du projet" in element.value for element in app.subheader))
        self.assertEqual(len(app.get("vega_lite_chart")), 1)

    def test_gantt_chart_dates_are_serialized_as_iso_strings(self):
        from services.plan import ensure_gantt, parse_gantt_tasks

        plan = ensure_gantt(PROJECT["plan"], PROJECT)
        rows = _gantt_chart_rows(parse_gantt_tasks(plan["markdown"]))
        self.assertEqual(rows[0]["start"], "2026-03-01")
        self.assertEqual(rows[0]["end_exclusive"], "2026-03-06")

    def test_risk_page_renders_project_risk_controls(self):
        with (
            patch("components.risk_manager.projects.list_projects", return_value=[PROJECT]),
            patch("components.risk_manager.risk_service.list_project_risks", return_value=[]),
        ):
            app = self._run("_risk_view")
        self.assertTrue(any(button.label == "Analyser les risques avec Gemini" for button in app.button))
        self.assertTrue(any("Matrice probabilité" in element.value for element in app.subheader))

    def test_analytics_renders_real_data_and_marks_missing_metrics(self):
        with (
            patch("components.analytics.projects.list_analytics_projects", return_value=[PROJECT]),
            patch("components.analytics.risk_manager.list_user_risks", return_value=[]),
        ):
            app = self._run("_analytics_view")
        self.assertTrue(any(widget.label == "Période planifiée" for widget in app.date_input))
        self.assertTrue(any("Projets actifs" == metric.label for metric in app.metric))
        self.assertTrue(any("ne stocke pas" in metric.help for metric in app.metric if metric.help))

    def test_analytics_keeps_project_metrics_when_risk_table_is_missing(self):
        missing_table = Exception("Could not find the table 'public.project_risks' in the schema cache (PGRST205)")
        with (
            patch("components.analytics.projects.list_analytics_projects", return_value=[PROJECT]),
            patch("components.analytics.risk_manager.list_user_risks", side_effect=missing_table),
        ):
            app = self._run("_analytics_view")
        self.assertTrue(any(metric.label == "Projets" and metric.value == "1" for metric in app.metric))
        self.assertTrue(any(metric.label == "Risques critiques ouverts" and metric.value == "N/D" for metric in app.metric))
        self.assertTrue(any("project_risks.sql" in element.value for element in app.code))


if __name__ == "__main__":
    unittest.main()
