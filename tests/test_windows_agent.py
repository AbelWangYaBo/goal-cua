from fastapi.testclient import TestClient
import asyncio
import httpx

from goalcua.windows_agent import create_app, generate_cert, main


class FakeDriver:
    platform = "win32"

    def __init__(self):
        self.commands = []

    def current_active_app(self):
        return "notepad.exe"

    def current_active_app_path(self):
        return r"C:\Windows\System32\notepad.exe"

    def current_identity(self):
        return {"hwnd": 1, "exe": "notepad.exe", "exe_path": r"C:\Windows\System32\notepad.exe", "title": "Untitled", "bounds": (0, 0, 800, 600)}

    def close(self):
        pass

    def observe(self):
        from goalcua.drivers.base import Observation

        return Observation(observation_id="obs-1", active_app="notepad.exe", elements=[{"id": "e1", "name": "Text Editor"}])

    def execute(self, command):
        self.commands.append(command)
        return {"status": "ok"}


def test_windows_agent_requires_token_and_enforces_allowlist():
    driver = FakeDriver()
    app = create_app(driver=driver, token="secret", allowed_apps=["notepad.exe"])
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/observe").status_code == 401
    headers = {"Authorization": "Bearer secret"}
    assert client.get("/observe", headers=headers).status_code == 200
    blocked = client.post("/execute", headers=headers, json={"verb": "open", "target": "calc.exe", "observation_id": "obs-1", "expected_active_app": "notepad.exe"})
    assert blocked.json()["status"] == "blocked"
    allowed = client.post("/execute", headers=headers, json={"verb": "click", "element_id": "e1", "observation_id": "obs-1", "expected_active_app": "notepad.exe"})
    assert allowed.json()["status"] == "ok"


def test_windows_agent_observe_enforces_allowlist():
    driver = FakeDriver()
    app = create_app(driver=driver, token="secret", allowed_apps=["other.exe"])
    client = TestClient(app)
    response = client.get("/observe", headers={"Authorization": "Bearer secret"})
    assert response.status_code == 403


def test_windows_agent_rejects_oversized_body_and_invalid_numbers():
    driver = FakeDriver()
    app = create_app(driver=driver, token="secret", allowed_apps=["notepad.exe"])
    client = TestClient(app)
    headers = {"Authorization": "Bearer secret"}
    assert client.post("/execute", headers=headers, json={"verb": "type", "text": "x" * 70000}).status_code == 413
    assert client.post("/execute", headers=headers, json={"verb": "click", "x": "NaN"}).status_code == 422


def test_windows_agent_limits_chunked_body_without_content_length():
    driver = FakeDriver()
    app = create_app(driver=driver, token="secret", allowed_apps=["notepad.exe"])

    async def chunks():
        yield b"x" * 70000

    async def call():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.post("/execute", content=chunks(), headers={"Authorization": "Bearer secret"})

    response = asyncio.run(call())
    assert response.status_code == 413


def test_generate_cert_creates_pem_files(tmp_path):
    cert = tmp_path / "agent-cert.pem"
    key = tmp_path / "agent-key.pem"
    generate_cert(cert, key, "goalcua-windows")
    assert cert.exists() and key.exists()


def test_generate_cert_cli_does_not_require_allowed_apps(tmp_path):
    cert = tmp_path / "agent-cert.pem"
    key = tmp_path / "agent-key.pem"
    code = main(["--generate-cert", "--host", "192.168.1.20", "--ssl-certfile", str(cert), "--ssl-keyfile", str(key)])
    assert code == 0
    assert cert.exists() and key.exists()
