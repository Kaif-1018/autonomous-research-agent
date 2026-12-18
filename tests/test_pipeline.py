import io
import runpy
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage, ToolMessage

from pipeline import ResearchStageError, StageEvent, run_research_pipeline


class ResearchPipelineTests(unittest.TestCase):
    def setUp(self):
        self.search_text = "s" * 801
        self.sources = [
            {"title": "Unavailable page", "url": "https://example.com/first", "snippet": "Search snippet", "page_text": ""},
            {"title": "Research article", "url": "https://example.com/second", "snippet": "", "page_text": "source text"},
        ]
        self.search = Mock()
        self.search.invoke.return_value = {"messages": [
            ToolMessage(content="Search results", name="web_search", tool_call_id="search", artifact=self.sources),
            AIMessage(content=self.search_text),
        ]}
        self.reader_text = "Research article\nURL: https://example.com/second\n\nPage excerpt:\nsource text"
        self.writer = Mock()
        self.writer.invoke.return_value = "research report"
        self.critic = Mock()
        self.critic.invoke.return_value = "critic feedback"
        agents = SimpleNamespace(
            build_search_agent=Mock(return_value=self.search),
            writer_chain=self.writer,
            critic_chain=self.critic,
        )
        patcher = patch.dict(sys.modules, {"agents": agents})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_success_preserves_stage_order_and_data_flow(self):
        events = []
        result = run_research_pipeline("solar energy", on_progress=events.append)

        self.assertEqual(result, {
            "search_results": self.search_text,
            "scraped_content": self.reader_text,
            "report": "research report",
            "feedback": "critic feedback",
        })
        self.assertEqual(events, [
            StageEvent("search", "running"),
            StageEvent("search", "completed", self.search_text),
            StageEvent("reader", "running"),
            StageEvent("reader", "completed", self.reader_text),
            StageEvent("writer", "running"),
            StageEvent("writer", "completed", "research report"),
            StageEvent("critic", "running"),
            StageEvent("critic", "completed", "critic feedback"),
        ])
        self.writer.invoke.assert_called_once_with({
            "topic": "solar energy",
            "research": f"SEARCH RESULTS:\n{self.search_text}\n\nSOURCE EVIDENCE:\n{self.reader_text}",
        })
        self.critic.invoke.assert_called_once_with({"report": "research report"})

    def test_reader_labels_snippets_when_extracted_pages_are_unavailable(self):
        self.sources[1]["page_text"] = ""
        result = run_research_pipeline("solar energy")
        self.assertEqual(
            result["scraped_content"],
            "Unavailable page\nURL: https://example.com/first\n\n"
            "Search snippet (page text unavailable):\nSearch snippet",
        )

    def test_failure_reports_stage_and_stops_later_work(self):
        events = []
        self.sources[0]["snippet"] = ""
        self.sources[1]["page_text"] = ""
        with self.assertRaises(ResearchStageError) as raised:
            run_research_pipeline("solar energy", on_progress=events.append)

        self.assertEqual(raised.exception.stage, "reader")
        self.assertIsInstance(raised.exception.__cause__, ValueError)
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
        self.sources[0]["snippet"] = ""
        self.sources[1]["page_text"] = ""
        errors = io.StringIO()
        with patch("builtins.input", return_value="solar energy"):
            with redirect_stdout(io.StringIO()), redirect_stderr(errors):
                with self.assertRaises(SystemExit) as raised:
                    runpy.run_module("pipeline", run_name="__main__")
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(errors.getvalue(), "The reader stage failed.\n")
