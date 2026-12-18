import time
import unittest
from threading import Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import create_app


class ResearchApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def start_run(self, topic="solar energy"):
        response = self.client.post("/api/research", json={"topic": topic})
        self.assertEqual(response.status_code, 202)
        self.assertEqual(set(response.json()), {"id"})
        return f"/api/research/{response.json()['id']}"

    def wait_for_terminal_state(self, path):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            if response.json()["status"] in {"completed", "failed"}:
                return response.json()
            time.sleep(0.01)
        self.fail("Research run did not reach a terminal state.")

    def test_validation_rejects_invalid_topics_before_starting_work(self):
        with patch("api.run_research_pipeline") as pipeline:
            for payload in ({}, {"topic": "   "}, {"topic": "a" * 501}, {"topic": 123}):
                with self.subTest(payload=payload):
                    response = self.client.post("/api/research", json=payload)
                    self.assertEqual(response.status_code, 422)
                    self.assertIn("detail", response.json())
            pipeline.assert_not_called()

    def test_unknown_run_returns_404(self):
        response = self.client.get("/api/research/missing")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Research run not found."})

    def test_run_reports_progress_and_completes_in_stage_order(self):
        reader_started = Event()
        release_reader = Event()

        def read(*_args):
            reader_started.set()
            if not release_reader.wait(timeout=5):
                raise TimeoutError("Reader was not released by the test.")
            return "source text"

        with (
            patch("pipeline._search", return_value=("search results", [])),
            patch("pipeline._read", side_effect=read),
            patch("pipeline._write", return_value="report"),
            patch("pipeline._critique", return_value="feedback"),
        ):
            try:
                path = self.start_run("  solar energy  ")
                self.assertTrue(reader_started.wait(timeout=3))
                in_progress = self.client.get(path).json()
                self.assertEqual(in_progress["status"], "running")
                self.assertEqual(in_progress["topic"], "solar energy")
                self.assertEqual(in_progress["stages"], [
                    {"stage": "search", "status": "completed"},
                    {"stage": "reader", "status": "running"},
                    {"stage": "writer", "status": "pending"},
                    {"stage": "critic", "status": "pending"},
                ])
                self.assertEqual(in_progress["outputs"], {
                    "search": "search results", "reader": None, "writer": None, "critic": None,
                })
            finally:
                release_reader.set()
            completed = self.wait_for_terminal_state(path)

        self.assertEqual(completed["status"], "completed")
        self.assertTrue(all(stage["status"] == "completed" for stage in completed["stages"]))
        self.assertEqual(completed["outputs"], {
            "search": "search results", "reader": "source text",
            "writer": "report", "critic": "feedback",
        })
        self.assertIsNone(completed["error"])

    def test_failure_preserves_outputs_and_hides_provider_error(self):
        with (
            patch("pipeline._search", return_value=("search results", [])),
            patch("pipeline._read", side_effect=RuntimeError("private provider details")),
            patch("pipeline._write") as writer,
        ):
            failed = self.wait_for_terminal_state(self.start_run())
            writer.assert_not_called()

        self.assertEqual(failed["status"], "failed")
        self.assertEqual([stage["status"] for stage in failed["stages"]],
                         ["completed", "failed", "pending", "pending"])
        self.assertEqual(failed["outputs"]["search"], "search results")
        self.assertIsNone(failed["outputs"]["reader"])
        self.assertEqual(failed["error"], {"stage": "reader", "message": "The reader stage failed."})

    def test_separate_runs_queue_when_workers_are_busy(self):
        release_workers = Event()

        def search(topic):
            if not release_workers.wait(timeout=5):
                raise TimeoutError("Workers were not released by the test.")
            return topic, []

        with (
            patch("pipeline._search", side_effect=search),
            patch("pipeline._read", return_value="source"),
            patch("pipeline._write", return_value="report"),
            patch("pipeline._critique", return_value="feedback"),
        ):
            try:
                topics = ("solar", "wind", "hydropower")
                paths = [self.start_run(topic) for topic in topics]
                self.assertEqual(len(set(paths)), len(topics))
                queued = self.client.get(paths[-1]).json()
                self.assertEqual(queued["status"], "queued")
                self.assertTrue(all(stage["status"] == "pending" for stage in queued["stages"]))
            finally:
                release_workers.set()
            for path, topic in zip(paths, topics):
                result = self.wait_for_terminal_state(path)
                self.assertEqual(result["status"], "completed")
                self.assertEqual(result["outputs"]["search"], topic)

    def test_cors_allows_local_frontend_origin_only(self):
        for origin, status in (("http://localhost:5173", 200), ("https://example.com", 400)):
            with self.subTest(origin=origin):
                response = self.client.options("/api/research", headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type",
                })
                self.assertEqual(response.status_code, status)
                if status == 200:
                    self.assertEqual(response.headers["Access-Control-Allow-Origin"], origin)
                else:
                    self.assertNotIn("Access-Control-Allow-Origin", response.headers)
