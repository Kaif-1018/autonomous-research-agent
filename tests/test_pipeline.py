import io
import runpy
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pipeline import ResearchStageError, StageEvent, run_research_pipeline


class ResearchPipelineTests(unittest.TestCase):
    def setUp(self):
        self.search_text = "s" * 801
        self.search = self.agent(self.search_text)
        self.reader = self.agent("source text")
        self.writer = Mock()
        self.writer.invoke.return_value = "research report"
        self.critic = Mock()
        self.critic.invoke.return_value = "critic feedback"
        agents = SimpleNamespace(
            build_search_agent=Mock(return_value=self.search),
            build_reader_agent=Mock(return_value=self.reader),
            writer_chain=self.writer,
            critic_chain=self.critic,
        )
        patcher = patch.dict(sys.modules, {"agents": agents})
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def agent(content):
        agent = Mock()
        agent.invoke.return_value = {"messages": [SimpleNamespace(content=content)]}
        return agent

    def test_success_preserves_stage_order_and_data_flow(self):
        events = []
        result = run_research_pipeline("solar energy", on_progress=events.append)

        self.assertEqual(result, {
            "search_results": self.search_text,
            "scraped_content": "source text",
            "report": "research report",
            "feedback": "critic feedback",
        })
        self.assertEqual(events, [
            StageEvent("search", "running"),
            StageEvent("search", "completed", self.search_text),
            StageEvent("reader", "running"),
            StageEvent("reader", "completed", "source text"),
            StageEvent("writer", "running"),
            StageEvent("writer", "completed", "research report"),
            StageEvent("critic", "running"),
            StageEvent("critic", "completed", "critic feedback"),
        ])
        reader_prompt = self.reader.invoke.call_args.args[0]["messages"][0][1]
        self.assertTrue(reader_prompt.endswith("Search Results:\n" + self.search_text[:800]))
        self.writer.invoke.assert_called_once_with({
            "topic": "solar energy",
            "research": f"SEARCH RESULTS:\n{self.search_text}\n\nDETAILED SCRAPED CONTENT:\nsource text",
        })
        self.critic.invoke.assert_called_once_with({"report": "research report"})

    def test_failure_reports_stage_and_stops_later_work(self):
        events = []
        failure = RuntimeError("service details")
        self.reader.invoke.side_effect = failure
        with self.assertRaises(ResearchStageError) as raised:
            run_research_pipeline("solar energy", on_progress=events.append)

        self.assertEqual(raised.exception.stage, "reader")
        self.assertIs(raised.exception.__cause__, failure)
        self.assertEqual(events, [
            StageEvent("search", "running"),
            StageEvent("search", "completed", self.search_text),
            StageEvent("reader", "running"),
            StageEvent("reader", "failed"),
        ])
        self.writer.invoke.assert_not_called()
        self.critic.invoke.assert_not_called()

    def test_cli_prints_report_and_feedback(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="solar energy"), redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                runpy.run_module("pipeline", run_name="__main__")
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("research report", output.getvalue())
        self.assertIn("critic feedback", output.getvalue())

    def test_cli_returns_failure_without_exposing_service_details(self):
        self.reader.invoke.side_effect = RuntimeError("service details")
        errors = io.StringIO()
        with patch("builtins.input", return_value="solar energy"):
            with redirect_stdout(io.StringIO()), redirect_stderr(errors):
                with self.assertRaises(SystemExit) as raised:
                    runpy.run_module("pipeline", run_name="__main__")
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(errors.getvalue(), "The reader stage failed.\n")
