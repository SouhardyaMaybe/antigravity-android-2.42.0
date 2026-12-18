"""Authenticated IPC client for the Android System Gateway."""
import json
import os
import urllib.request
import urllib.error
from typing import Dict, Any


def _metadata_candidates(filename: str) -> list[str]:
    candidates = []
    home = os.environ.get("HOME")
    if home:
        candidates.append(os.path.join(home, "logs", filename))
    try:
        from ..context import path_resolver
        app_root = path_resolver.load_paths().get("app_root")
        if app_root:
            candidates.append(os.path.join(app_root, "logs", filename))
    except Exception:
        pass
    candidates.extend([
        f"/data/user/0/com.agy.dev/files/logs/{filename}",
        f"/data/user/0/com.agy/files/logs/{filename}",
    ])
    return candidates


def _read_metadata(filename: str) -> str:
    for path in _metadata_candidates(filename):
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as stream:
                    value = stream.read().strip()
                    if value:
                        return value
            except Exception:
                pass
    return ""


def resolve_gateway_url() -> str:
    if "AGY_GATEWAY_URL" in os.environ:
        return os.environ["AGY_GATEWAY_URL"]
    port = _read_metadata("gateway.port")
    if port.isdigit():
        return f"http://127.0.0.1:{port}/gateway"
    is_dev = (
        os.environ.get("DEV_MODE") == "1"
        or os.environ.get("AGY_APPLICATION_ID") == "com.agy.dev"
        or "com.agy.dev" in (os.environ.get("HOME") or "")
    )
    return "http://127.0.0.1:45161/gateway" if is_dev else "http://127.0.0.1:45160/gateway"


def resolve_gateway_token() -> str:
    return os.environ.get("AGY_GATEWAY_TOKEN") or _read_metadata("gateway.token")


def request_headers() -> Dict[str, str]:
    headers = {"Content-Type": "application/json"}
    token = resolve_gateway_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def alternate_gateway_url(url: str) -> str:
    # SystemGatewayServer tries the configured port first, then configured + 2.
    fallbacks = {
        ":45160/": ":45162/",
        ":45162/": ":45160/",
        ":45161/": ":45163/",
        ":45163/": ":45161/",
    }
    for current, alternate in fallbacks.items():
        if current in url:
            return url.replace(current, alternate)
    return ""


def send_command(command: str, payload: Dict[str, Any] = None, gateway_url: str = None) -> Dict[str, Any]:
    url = gateway_url or resolve_gateway_url()
    packet = {"command": command, "payload": payload or {}}
    data = json.dumps(packet).encode("utf-8")
    headers = request_headers()
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=1.0) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError) as exc:
        if gateway_url is None:
            alt_url = alternate_gateway_url(url)
            if alt_url:
                try:
                    alt_req = urllib.request.Request(alt_url, data=data, headers=headers)
                    with urllib.request.urlopen(alt_req, timeout=1.0) as resp:
                        return json.loads(resp.read().decode("utf-8"))
                except Exception:
                    pass
        return {"ok": False, "fallback": True, "error": str(exc), "packet": packet}


DEFAULT_GATEWAY_URL = resolve_gateway_url()
