import httpx

from goalcua.config import load_framework_config
from goalcua.model_client import ModelClient
from pathlib import Path


def test_model_client_calls_openai_compatible_endpoint():
    config = load_framework_config(Path("examples/full-framework.toml"))
    endpoint = config.models[0]
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"verb":"done"}'}}], "usage": {"total_tokens": 10}})

    client = ModelClient(transport=httpx.MockTransport(handler))
    result = client.chat(endpoint, [{"role": "user", "content": "hello"}])
    assert result.content == '{"verb":"done"}'
    assert calls[0].url.path.endswith("/chat/completions")


def test_model_client_blocks_untrusted_endpoint_for_secret_data():
    config = load_framework_config(Path("examples/full-framework.toml"))
    client = ModelClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    try:
        client.chat(config.models[2], [{"role": "user", "content": "secret"}], min_trust=4, data_class="secret")
    except ValueError:
        pass
    else:
        raise AssertionError("untrusted endpoint should be blocked")


def test_model_client_rejects_remote_http():
    config = load_framework_config(Path("examples/full-framework.toml"))
    endpoint = config.models[2]
    endpoint.base_url = "http://api.example.com/v1"
    endpoint.api_key_env = ""
    client = ModelClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    try:
        client.chat(endpoint, [{"role": "user", "content": "x"}])
    except ValueError:
        pass
    else:
        raise AssertionError("remote HTTP should be rejected")


def test_model_client_streams_response_limit():
    class Chunked(httpx.SyncByteStream):
        def __iter__(self):
            yield b"x" * 1000
            yield b"y" * 1000
    config = load_framework_config(Path("examples/full-framework.toml"))
    client = ModelClient(max_response_bytes=100, transport=httpx.MockTransport(lambda request: httpx.Response(200, stream=Chunked())))
    try:
        client.chat(config.models[0], [{"role": "user", "content": "x"}])
    except ValueError:
        pass
    else:
        raise AssertionError("response limit should be enforced")
