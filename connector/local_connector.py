#!/usr/bin/env python3
"""Local-only Skill Atlas connector.

The connector is intentionally separate from the public dashboard repository.
It binds to loopback, discovers allowlisted local roots, and returns only the
sanitized metadata produced by build_local.collect().
"""

from __future__ import annotations

import argparse
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from build_local import collect


CLIENT_HEADER = "Skill Atlas Public Shell/1"
PUBLIC_ORIGIN = "https://smile199705.github.io"


def resolve_panel_file() -> Path:
    configured = os.environ.get("SKILL_ATLAS_PANEL", "").strip()
    candidates = [
        Path(configured).expanduser() if configured else None,
        Path(__file__).resolve().parent.parent / "index.html",
        Path(__file__).resolve().parent.parent / "Skillscape-技能图鉴" / "index.html",
        Path(__file__).with_name("panel.html"),
    ]
    for candidate in candidates:
        if candidate and candidate.is_file() and not candidate.is_symlink():
            return candidate
    return Path(__file__).resolve().parent.parent / "index.html"


PANEL_FILE = resolve_panel_file()


def origin_allowed(origin: str) -> bool:
    if origin == PUBLIC_ORIGIN:
        return True
    if origin.startswith("http://127.0.0.1:"):
        return True
    if origin.startswith("http://localhost:"):
        return True
    return False


def loopback_host_allowed(host: str) -> bool:
    hostname = host.split(":", 1)[0].strip("[]").lower()
    return hostname in {"127.0.0.1", "localhost", "::1"}


def add_candidate(candidates: list[Path], raw: Path) -> None:
    try:
        path = raw.expanduser()
        if path.is_symlink() or not path.is_dir():
            return
        resolved = path.resolve()
    except OSError:
        return
    if resolved not in candidates:
        candidates.append(resolved)


def discover_roots() -> list[Path]:
    candidates: list[Path] = []
    home = Path.home()

    for path in (
        home / ".codex" / "skills",
        home / ".agents" / "skills",
        home / ".codex" / "plugins" / "cache",
    ):
        add_candidate(candidates, path)

    # Discover workspace-local roots from the connector's current directory.
    current = Path.cwd().resolve()
    for base in (current, *list(current.parents)[:6]):
        for relative in (
            Path(".agents") / "skills",
            Path(".codex") / "skills",
            Path(".codex") / "plugins" / "cache",
        ):
            add_candidate(candidates, base / relative)

    # Optional local configuration. Each non-empty, non-comment line is a root.
    config_path = home / ".config" / "skill-atlas" / "roots.txt"
    try:
        if config_path.is_file() and not config_path.is_symlink():
            for line in config_path.read_text(encoding="utf-8").splitlines():
                value = line.strip()
                if value and not value.startswith("#"):
                    add_candidate(candidates, Path(value))
    except OSError:
        pass

    extra_roots = os.environ.get("SKILL_ATLAS_ROOTS", "")
    for value in extra_roots.split(os.pathsep):
        if value.strip():
            add_candidate(candidates, Path(value.strip()))

    return candidates


class ConnectorHandler(BaseHTTPRequestHandler):
    server_version = "SkillAtlasConnector/1"

    def log_message(self, format: str, *args: object) -> None:
        # Keep logs free of request headers and response data.
        super().log_message(format, *args)

    def _origin(self) -> str:
        return self.headers.get("Origin", "")

    def _authorized(self) -> bool:
        origin = self._origin()
        client_ok = self.headers.get("X-Skill-Atlas-Client") == CLIENT_HEADER
        if origin:
            return origin_allowed(origin) and client_ok
        return loopback_host_allowed(self.headers.get("Host", "")) and client_ok

    def _cors_headers(self) -> None:
        origin = self._origin()
        if origin_allowed(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "X-Skill-Atlas-Client")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Vary", "Origin")

    def _json(self, payload: dict[str, object], status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _panel(self) -> None:
        try:
            data = PANEL_FILE.read_bytes()
        except OSError:
            self._json({"ok": False, "error": "panel_not_found"}, HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        if not origin_allowed(self._origin()) and not loopback_host_allowed(self.headers.get("Host", "")):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        if route in {"/", "/panel"} and loopback_host_allowed(self.headers.get("Host", "")):
            self._panel()
            return
        if not self._authorized():
            self._json({"ok": False, "error": "origin_not_allowed"}, HTTPStatus.FORBIDDEN)
            return

        if route == "/health":
            self._json(
                {
                    "ok": True,
                    "protocol": 1,
                    "connector": "skill-atlas-local",
                    "capabilities": ["catalog-metadata"],
                }
            )
            return

        if route in {"/api/catalog", "/api/refresh"}:
            roots = discover_roots()
            items = collect(roots)
            self._json(
                {
                    "ok": True,
                    "protocol": 1,
                    "snapshot": "本机实时扫描",
                    "items": items,
                }
            )
            return

        self._json({"ok": False, "error": "not_found"}, HTTPStatus.NOT_FOUND)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Skill Atlas loopback connector")
    parser.add_argument("--port", type=int, default=4178)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), ConnectorHandler)
    print(f"Skill Atlas Connector listening on http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
