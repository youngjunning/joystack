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
    {"name": "local:large", "size": 20, "capabilities": ["completion"]},
]}
GENERATION = {"done": True, "response": "candidate",
              "prompt_eval_count": 12, "eval_count": 2}


class OllamaHandler(BaseHTTPRequestHandler):
    requests = []
    tags_payload = MODELS
    generation_payload = GENERATION

    def do_GET(self):
        self.send_json(self.tags_payload)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        self.requests.append(json.loads(self.rfile.read(length)))
        self.send_json(self.generation_payload)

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
        self.assertEqual(OllamaHandler.requests[0]["model"], "local:large")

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
        self.assertEqual(self.call("run", "--task", "summarize", input_text="data")["status"],
                         "skipped")


if __name__ == "__main__":
    unittest.main()
