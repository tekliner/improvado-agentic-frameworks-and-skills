import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import unittest


class TestNotebookClient(unittest.TestCase):
    def test_delete_cell_posts_cell_id_to_recipe_api(self):
        root = Path(__file__).resolve().parents[1]
        clients = (
            root / 'skills/notebook-editor/notebook_client.py',
            root / 'plugins/improvado-agentic-frameworks-and-skills/skills/notebook-editor/notebook_client.py',
        )
        received = []

        class StubBackend(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
                received.append((self.command, self.path, body, self.headers))
                self.send_response(202)
                self.end_headers()

            do_DELETE = do_POST

            def log_message(self, format, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), StubBackend)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as directory:
                env = {
                    **os.environ,
                    'NEXT_PUBLIC_AI_AGENT_BASE_URL': f'http://127.0.0.1:{server.server_port}',
                    'NEXT_PUBLIC_DTS_SESSION_ID': 'test-session',
                    'NEXT_PUBLIC_WORKSPACE_ID': 'test-workspace',
                }
                for client in clients:
                    with self.subTest(client=str(client.relative_to(root))):
                        received.clear()
                        result = subprocess.run(
                            [sys.executable, str(client), 'delete-cell',
                             '--notebook-id', 'recipe-test', '--cell-id', 'cell-test',
                             '--database-schema', 'test-schema'],
                            cwd=directory, env=env, capture_output=True, text=True, timeout=10,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(len(received), 1)
                        method, path, body, headers = received[0]
                        self.assertEqual(method, 'POST')
                        self.assertEqual(path, '/ai-assistant-backend/api/recipe/v3/recipe-test/cells/delete')
                        self.assertEqual(json.loads(body), {'cell_id': 'cell-test'})
                        self.assertEqual(headers['Cookie'], 'dts_sessionid=test-session')
                        self.assertEqual(headers['X-IM-WORKSPACE-ID'], 'test-workspace')
                        self.assertEqual(json.loads(result.stdout), {'status': 'deleted'})
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
