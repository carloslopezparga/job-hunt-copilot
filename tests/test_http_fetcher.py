"""Exercise the real HTTP code path against a local server (no internet required)."""

from __future__ import annotations

import http.server
import socket
import threading
from functools import partial

import pytest

from jobhunt.models import Company
from jobhunt.notify import NotifyError, TelegramApi, UrllibPoster
from jobhunt.sources import GreenhouseSource, HttpFetcher, SourceError, discover


@pytest.fixture
def server(fixtures_dir):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):  # keep test output clean
            pass

    handler = partial(Handler, directory=str(fixtures_dir))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class LocalGreenhouse(GreenhouseSource):
    base = ""

    def board_url(self, company):
        return f"{self.base}/greenhouse_{company.slug}.json"


def test_http_fetcher_downloads_and_parses(server):
    source = LocalGreenhouse(HttpFetcher(timeout=5, retries=0, delay=0))
    source.base = server
    jobs = source.fetch(Company("Northwind Quant", "greenhouse", "northwindquant", "quant_trading"))
    assert len(jobs) == 5


@pytest.fixture(params=[b"", b"HTTP/1.1 200 OK\r\nContent-Length: 900\r\n\r\n{", b"what?\r\n\r\n"],
                ids=["hangs up", "cuts halfway", "talks nonsense"])  # fmt: skip
def broken_server(request):
    """A server that answers with these bytes and closes."""
    with socket.create_server(("127.0.0.1", 0)) as listener:

        def serve():
            while True:
                try:
                    connection, _ = listener.accept()
                except OSError:  # closed: the test is over
                    return
                with connection:
                    connection.recv(4096)
                    connection.sendall(request.param)

        threading.Thread(target=serve, daemon=True).start()
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"


def test_one_board_that_fails_does_not_stop_the_others(broken_server, server, monkeypatch):
    monkeypatch.setattr("jobhunt.sources.base.time.sleep", lambda s: None)
    urls = {
        "broken": f"{broken_server}/x",
        "northwindquant": f"{server}/greenhouse_northwindquant.json",
    }
    monkeypatch.setattr(GreenhouseSource, "board_url", lambda self, company: urls[company.slug])
    boards = [Company(slug, "greenhouse", slug, "fintech") for slug in urls]
    result = discover(boards, HttpFetcher(timeout=5, retries=1, delay=0))
    assert result.counts == {"northwindquant": 5}
    assert result.errors["broken"].startswith("failed to fetch")


def test_the_bot_takes_a_fallen_line_for_an_error_of_telegram(broken_server, monkeypatch):
    monkeypatch.setattr("jobhunt.notify.API_BASE", broken_server)
    with pytest.raises(NotifyError, match="getUpdates failed"):
        TelegramApi("123:token", UrllibPoster(timeout=5)).get_updates(None, 0)


def test_http_fetcher_404_is_source_error(server):
    fetcher = HttpFetcher(timeout=5, retries=0, delay=0)
    with pytest.raises(SourceError, match="404"):
        fetcher.get_json(f"{server}/missing.json", key="x")
