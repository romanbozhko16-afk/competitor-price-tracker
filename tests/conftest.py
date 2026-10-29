from __future__ import annotations

import functools
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mock_site import build_site  # noqa: E402


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keep test output clean
        pass


class SiteServer:
    """Serves a folder over http://127.0.0.1:<port>/ and lets tests swap its content."""

    def __init__(self, root: Path):
        self.root = root
        handler = functools.partial(_QuietHandler, directory=str(root))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self.httpd.shutdown()


@pytest.fixture
def site_v1(tmp_path):
    root = build_site(tmp_path / "v1", version=1)
    server = SiteServer(root).start()
    yield server
    server.stop()


@pytest.fixture
def site_v2(tmp_path):
    root = build_site(tmp_path / "v2", version=2)
    server = SiteServer(root).start()
    yield server
    server.stop()


@pytest.fixture
def v1_root(tmp_path):
    return build_site(tmp_path / "files_v1", version=1)
