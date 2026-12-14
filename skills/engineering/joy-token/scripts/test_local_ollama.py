"""Exercise local discovery, cloud exclusion, and fallback without Ollama."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading
import unittest


SCRIPT = Path(__file__).with_name("local_ollama.py")
MODELS = {"models": [
    {"name": "remote:cloud", "size": 100000, "capabilities": ["completion"]},
    {"name": "embed:latest", "size": 50, "capabilities": ["embedding"]},
    {"name": "local:small", "size": 10, "capabilities": ["completion"]},
    {"name": "local:large", "size": 20, "capabilities": ["completion", "thinking"]},
]}
GENERATION = {"done": True, "response": "candidate",
              "prompt_eval_count": 12, "eval_count": 2,
              "prompt_eval_cached_count": 3, "total_duration": 125_000_000,
              "load_duration": 25_000_000}


class OllamaHandler(BaseHTTPRequestHandler):
    requests = []
    tags_payload = MODELS
    generation_payload = GENERATION
    generation_queue = None
    thinking_payload = {"thinking": {"values": [False, "low", "medium"],
                                      "default": "medium"}}

    def do_GET(self):
        self.send_json(self.tags_payload)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        payload = json.loads(self.rfile.read(length))
        if self.path == "/api/show":
            self.send_json(self.thinking_payload)
        else:
            self.requests.append(payload)
            response = (self.generation_queue.pop(0) if self.generation_queue is not None
                        else self.generation_payload)
            self.send_json(response)

    def send_json(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


class LocalOllamaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), OllamaHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def call(self, *args, host=None, input_text=None):
        import os
        environment = os.environ.copy()
        environment["OLLAMA_HOST"] = host or f"127.0.0.1:{self.server.server_port}"
        result = subprocess.run([sys.executable, str(SCRIPT), *args], input=input_text,
                                text=True, capture_output=True, timeout=5, env=environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def setUp(self):
        OllamaHandler.tags_payload = MODELS
        OllamaHandler.generation_payload = GENERATION
        OllamaHandler.generation_queue = None
        OllamaHandler.thinking_payload = {"thinking": {"values": [False, "low", "medium"],
                                                       "default": "medium"}}
        OllamaHandler.requests.clear()

    def test_probe_only_reports_downloaded_text_models(self):
        self.assertEqual(self.call("probe"),
                         {"status": "ready", "models": ["local:large", "local:small"]})

    def test_run_uses_installed_model_and_never_pulls_missing_model(self):
        OllamaHandler.requests.clear()
        skipped = self.call("run", "--task", "summarize", "--model", "remote:cloud",
                            input_text="data")
        self.assertEqual(skipped["status"], "skipped")
        self.assertFalse(OllamaHandler.requests)
        answer = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(answer["status"], "ok")
        self.assertEqual(answer["model"], "local:large")
        self.assertTrue(answer["attempted"])
        self.assertEqual(answer["prompt_eval_count"], 12)
        self.assertEqual(answer["eval_count"], 2)
        self.assertEqual(answer["prompt_eval_cached_count"], 3)
        self.assertEqual(answer["total_duration_ms"], 125)
        self.assertEqual(answer["load_duration_ms"], 25)
        self.assertEqual(answer["thinking_mode"], "off")
        self.assertEqual(answer["generation_attempts"], 1)
        self.assertEqual(OllamaHandler.requests[0]["model"], "local:large")
        self.assertIs(OllamaHandler.requests[0]["think"], False)
        self.assertEqual(OllamaHandler.requests[0]["options"]["num_predict"], 1024)

    def test_output_limit_can_be_selected_within_bounds(self):
        self.call("run", "--task", "summarize", "--max-output", "2048", input_text="data")
        self.assertEqual(OllamaHandler.requests[0]["options"]["num_predict"], 2048)
        invalid = subprocess.run([sys.executable, str(SCRIPT), "run", "--task", "summarize",
                                  "--max-output", "4096"], text=True, capture_output=True)
        self.assertNotEqual(invalid.returncode, 0)

    def test_model_default_does_not_override_thinking(self):
        answer = self.call("run", "--task", "summarize", "--thinking", "model-default",
                           input_text="data")
        self.assertEqual(answer["thinking_mode"], "model-default")
        self.assertNotIn("think", OllamaHandler.requests[0])

    def test_unsupported_non_thinking_skips_without_generation(self):
        OllamaHandler.thinking_payload = {"thinking": {"values": ["low", "medium"]}}
        answer = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(answer["status"], "skipped")
        self.assertFalse(answer["attempted"])
        self.assertFalse(OllamaHandler.requests)

    def test_unavailable_thinking_metadata_skips_without_generation(self):
        OllamaHandler.thinking_payload = None
        answer = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(answer["status"], "skipped")
        self.assertFalse(answer["attempted"])
        self.assertFalse(OllamaHandler.requests)

    def test_remote_host_is_rejected_without_request(self):
        self.assertEqual(self.call("probe", host="https://ollama.com")["status"], "skipped")

    def test_absent_service_is_a_nonblocking_skip(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), OllamaHandler) as closed_server:
            port = closed_server.server_port
        self.assertEqual(self.call("probe", host=f"127.0.0.1:{port}")["status"], "skipped")

    def test_malformed_server_responses_are_nonblocking_skips(self):
        for bad_tags in (None, [], {"models": [None]}):
            with self.subTest(tags=bad_tags):
                OllamaHandler.tags_payload = bad_tags
                self.assertEqual(self.call("probe")["status"], "skipped")
        OllamaHandler.tags_payload = {"models": [
            {"name": "local:large", "size": 20, "capabilities": ["completion"]},
        ]}
        OllamaHandler.generation_payload = []
        invalid = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(invalid["status"], "skipped")
        self.assertTrue(invalid["attempted"])
        self.assertNotIn("prompt_eval_count", invalid)

    def test_incomplete_answer_preserves_available_usage(self):
        OllamaHandler.generation_payload = {**GENERATION, "done_reason": "length"}
        incomplete = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(incomplete["status"], "skipped")
        self.assertEqual(incomplete["reason"],
                         "model stopped because of length; configured output limit not confirmed")
        self.assertTrue(incomplete["attempted"])
        self.assertEqual(incomplete["generation_attempts"], 2)
        self.assertEqual(incomplete["prompt_eval_count"], 24)
        self.assertEqual(incomplete["eval_count"], 4)
        OllamaHandler.generation_payload = {**GENERATION, "done_reason": "length",
                                             "eval_count": 1024}
        at_limit = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(at_limit["reason"], "model reached 1024-token output limit")
        OllamaHandler.generation_payload = {key: value for key, value in
                                             {**GENERATION, "done_reason": "length"}.items()
                                             if key != "eval_count"}
        unknown_count = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(unknown_count["reason"],
                         "model stopped because of length; configured output limit not confirmed")

    def test_length_retries_once_with_compact_answer_and_aggregated_usage(self):
        OllamaHandler.generation_queue = [
            {**GENERATION, "done_reason": "length", "eval_count": 1024},
            {**GENERATION, "response": "complete compact candidate"}]
        result = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["response"], "complete compact candidate")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["prompt_eval_count"], 24)
        self.assertEqual(result["eval_count"], 1026)
        self.assertEqual(result["total_duration_ms"], 250)
        self.assertEqual(len(OllamaHandler.requests), 2)
        self.assertIn("complete, compact answer", OllamaHandler.requests[1]["prompt"])
        self.assertIn("preserve any requested explanation", OllamaHandler.requests[1]["prompt"])

    def test_compact_retry_can_decline_without_accepting_partial_answer(self):
        OllamaHandler.generation_queue = [
            {**GENERATION, "done_reason": "length", "eval_count": 1024},
            {**GENERATION, "response": "NEEDS_MORE_OUTPUT"}]
        result = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["eval_count"], 1026)

    def test_failed_second_response_counts_call_without_partial_usage(self):
        OllamaHandler.generation_queue = [
            {**GENERATION, "done_reason": "length", "eval_count": 1024}, None]
        result = self.call("run", "--task", "summarize", input_text="data")
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertIsNone(result["eval_count"])
        self.assertIsNone(result["prompt_eval_count"])


if __name__ == "__main__":
    unittest.main()
