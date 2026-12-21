from goalcua.config import load_framework_config
from goalcua.network import NetworkExecutor
from pathlib import Path

import httpx
import base64
import hashlib

from goalcua.framework import GoalCUAFramework
from goalcua.network import NetworkRequest


def test_network_executor_denies_unlisted_destination():
    config = load_framework_config(Path("examples/full-framework.toml"))
    executor = NetworkExecutor(config)
    assert executor.check("https://example.com").allowed is False
    assert executor.check("https://api.github.com").allowed is True


def test_network_redirect_is_rechecked(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.network.follow_redirects = True
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://evil.example/steal"})

    framework = GoalCUAFramework(config, transport=httpx.MockTransport(handler))
    result = framework.execute_network(NetworkRequest("GET", "https://api.github.com", {}))
    assert result["status"] == "blocked"
    assert calls == ["https://api.github.com"]


def test_network_response_size_is_bounded(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    framework = GoalCUAFramework(config, transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"x" * 1000)))
    framework.max_response_bytes = 100
    result = framework.execute_network(NetworkRequest("GET", "https://api.github.com", {}))
    assert result["status"] == "blocked"


def test_chunked_response_is_bounded_without_content_length(tmp_path):
    class Chunked(httpx.SyncByteStream):
        def __iter__(self):
            yield b"x" * 200
            yield b"y" * 200

    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    framework = GoalCUAFramework(config, transport=httpx.MockTransport(lambda request: httpx.Response(200, stream=Chunked())))
    framework.max_response_bytes = 300
    result = framework.execute_network(NetworkRequest("GET", "https://api.github.com", {}))
    assert result["status"] == "blocked"


def test_relative_redirect_and_303_method(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.network.allow = ["https://api.github.com/v1/start", "https://api.github.com/v1/next"]
    config.network.follow_redirects = True
    calls = []

    def handler(request):
        calls.append((request.method, str(request.url), dict(request.headers)))
        if len(calls) == 1:
            return httpx.Response(303, headers={"location": "/v1/next"})
        return httpx.Response(200, content=b"ok")

    framework = GoalCUAFramework(config, transport=httpx.MockTransport(handler))
    result = framework.execute_network(NetworkRequest("POST", "https://api.github.com/v1/start", {"Authorization": "Bearer secret"}, b"body"))
    assert result["status"] == "ok"
    assert calls[1][0] == "GET"
    assert calls[1][1] == "https://api.github.com/v1/next"


def test_cross_origin_redirect_strips_sensitive_headers(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.network.allow = ["https://api.github.com", "https://api.example.com/next"]
    config.network.follow_redirects = True
    calls = []

    def handler(request):
        calls.append(dict(request.headers))
        if len(calls) == 1:
            return httpx.Response(302, headers={"location": "https://api.example.com/next"})
        return httpx.Response(200, content=b"ok")

    framework = GoalCUAFramework(config, transport=httpx.MockTransport(handler))
    framework.execute_network(NetworkRequest("GET", "https://api.github.com", {"Authorization": "Bearer secret", "X-Api-Key": "secret"}))
    assert "authorization" not in {k.lower() for k in calls[1]}
    assert "x-api-key" not in {k.lower() for k in calls[1]}


def test_cross_origin_redirect_uses_safe_header_allowlist(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.network.allow = ["https://api.github.com", "https://api.example.com/next"]
    config.network.follow_redirects = True
    calls = []

    def handler(request):
        calls.append(dict(request.headers))
        if len(calls) == 1:
            return httpx.Response(302, headers={"location": "https://api.example.com/next"})
        return httpx.Response(200, content=b"ok")

    framework = GoalCUAFramework(config, transport=httpx.MockTransport(handler))
    framework.execute_network(NetworkRequest("GET", "https://api.github.com", {"X-Auth-Token": "secret", "Accept": "application/json"}))
    assert "x-auth-token" not in {k.lower() for k in calls[1]}
    assert "accept" in {k.lower() for k in calls[1]}


def test_receipt_records_final_url_and_method(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    config.network.allow = ["https://api.github.com/start", "https://api.github.com/next"]
    config.network.follow_redirects = True
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(303, headers={"location": "/next"})
        return httpx.Response(200, content=b"ok")

    framework = GoalCUAFramework(config, transport=httpx.MockTransport(handler))
    result = framework.execute_network(NetworkRequest("POST", "https://api.github.com/start", {}, b"body"))
    payload = result["receipt"]["payload"]
    assert payload["final_url"] == "https://api.github.com/next"
    assert payload["final_method"] == "GET"
    assert len(payload["request_chain"]) == 2


def test_binary_response_returns_base64(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.receipts.key_path = str(tmp_path / "receipt_key.pem")
    framework = GoalCUAFramework(config, transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"\xff\x00")))
    result = framework.execute_network(NetworkRequest("GET", "https://api.github.com", {}))
    assert result["body"] is None
    assert result["body_base64"] == "/wA="
    assert result["receipt"]["payload"]["response_body_sha256"] == hashlib.sha256(b"\xff\x00").hexdigest()
