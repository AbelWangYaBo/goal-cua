from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .drivers.browser import BrowserDriver, NativeBrowserBackend
from .windows_smoke import save_observation


PAGE = b"""<!doctype html>
<html><body>
<h1>GoalCUA Browser Smoke</h1>
<input id="name" placeholder="Name">
<button id="submit">Submit</button>
<div id="result"></div>
<script>
document.getElementById('submit').onclick = () => {
  document.getElementById('result').textContent = 'Hello ' + document.getElementById('name').value;
};
</script>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(PAGE)))
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, fmt, *args):
        pass


def run_smoke(output: Path, executable_path: str | None = None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    driver = BrowserDriver(backend=NativeBrowserBackend(headless=True, executable_path=executable_path), enable_input=True)
    try:
        initial = driver.observe()
        save_observation(output, "01-initial", initial)
        opened = driver.execute({"verb": "open", "target": url, "observation_id": initial.observation_id, "expected_active_app": initial.active_app})
        if opened.get("status") != "ok":
            raise RuntimeError(f"open failed: {opened}")
        driver.backend._ensure_page().wait_for_load_state("domcontentloaded")
        observed = driver.observe()
        save_observation(output, "02-form", observed)
        input_element = next(item for item in observed.elements if item.get("role") == "input")
        button = next(item for item in observed.elements if item.get("role") == "button")
        command = {"observation_id": observed.observation_id, "expected_active_app": observed.active_app}
        typed = driver.execute({"verb": "type", "element_id": input_element["id"], "text": "GoalCUA", **command})
        if typed.get("status") != "ok":
            raise RuntimeError(f"type failed: {typed}")
        clicked = driver.execute({"verb": "click", "element_id": button["id"], **command})
        if clicked.get("status") != "ok":
            raise RuntimeError(f"click failed: {clicked}")
        final = driver.observe()
        save_observation(output, "03-final", final)
        text = driver.backend._ensure_page().locator("#result").inner_text()
        if text != "Hello GoalCUA":
            raise RuntimeError(f"unexpected result text: {text}")
        return {"status": "ok", "url": final.active_app, "result": text, "output": str(output)}
    finally:
        driver.close()
        server.shutdown()
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="goalcua-browser-smoke")
    parser.add_argument("--output", default="runs/browser-smoke")
    parser.add_argument("--executable-path")
    args = parser.parse_args(argv)
    print(json.dumps(run_smoke(Path(args.output), args.executable_path), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
