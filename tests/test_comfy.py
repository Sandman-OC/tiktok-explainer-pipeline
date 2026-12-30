"""The account owner's rule of 30 Dec 2026 for ComfyUI, which runs their own
jobs too: use it only while its queue is empty, never cancel a job, and wait
while the Game mode widget is holding work."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from tiktok import comfy

# /queue as ComfyUI answers it: each entry is a number, a job id and its graph.
OWNERS_JOB = [7, "0f3c5f7e-6a53-4c59-9d43-0c1f4f1c2b11", {}, {"client_id": "owner"}, ["9"]]
RUNNING = {"queue_running": [OWNERS_JOB], "queue_pending": []}
WAITING = {"queue_running": [], "queue_pending": [OWNERS_JOB]}
EMPTY = {"queue_running": [], "queue_pending": []}
DONE = {"job": {"status": {"status_str": "success"},
                "outputs": {"out": {"images": [{"filename": "a.png", "subfolder": "", "type": "temp"}]}}}}


class Server(BaseHTTPRequestHandler):
    def answer(self):
        path = self.path.split("?")[0]
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if path == "/queue":
            state = self.server.queue.pop(0) if len(self.server.queue) > 1 else self.server.queue[0]
            self.server.seen.append(("queue", state == EMPTY))
            body = json.dumps(state).encode()
        else:
            self.server.seen.append((self.command, path))
            body = {"/prompt": b'{"prompt_id": "job"}', "/history/job": json.dumps(DONE).encode(),
                    "/view": b"picture"}.get(path, b"")
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_DELETE = answer

    def log_message(self, *args):
        pass


class SharedQueue(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Server)
        self.server.queue, self.server.seen = [EMPTY], []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        for patch in (mock.patch.object(comfy, "URL", f"http://127.0.0.1:{self.server.server_port}"),
                      mock.patch.dict("os.environ", {"TIKTOK_GAME_HOLD": ""})):
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_job_waits_for_the_owners_jobs_and_touches_none_of_them(self):
        self.server.queue = [RUNNING, WAITING, EMPTY]
        with mock.patch.object(comfy.gamehold, "widget_holds", return_value=False):
            comfy.run({}, poll=0.01)
        self.assertEqual(self.server.seen, [("queue", False), ("queue", False), ("queue", True), ("POST", "/prompt"),
                                            ("GET", "/history/job"), ("GET", "/view")])

    def test_a_job_waits_while_the_widget_holds_work(self):
        holds, sent_while_held = [True, True, False], []

        def widget():
            sent_while_held.append(any(path == "/prompt" for _, path in self.server.seen))
            return holds.pop(0) if holds else False

        with mock.patch.object(comfy.gamehold, "widget_holds", side_effect=widget), \
                mock.patch.object(comfy.gamehold.time, "sleep"):
            comfy.run({}, poll=0.01)
        self.assertEqual(sent_while_held, [False] * 3)
        self.assertIn(("POST", "/prompt"), self.server.seen)


if __name__ == "__main__":
    unittest.main()
