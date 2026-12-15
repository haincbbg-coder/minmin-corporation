"""Integration with MinMin OS (MCP Hub) and MinMin Office (MCP gateway) over JSON-RPC 2.0.

Contracts (verified against source, see docs/INTEGRATION_CONTRACTS.md):
- MinMin OS: POST {MMC_OS_URL}/hub/mcp, header `Authorization: Bearer <STATE_DIR/.hub_token>`, local only.
  Work is delegated with tool `minmin_task` (queues a Kanban job run by the owner's chosen AI brain).
- MinMin Office: POST {MMC_OFFICE_URL}/mcp, `Authorization: Bearer <khoá kết nối>` (30-day key, 240 rpc/min).
  Read tools: du_an_danh_sach, cv_danh_sach, ...; write tool cv_tao only via YELLOW governance.

Secrets come from environment variables only and are never written to the repo or the DB.
"""
from __future__ import annotations

import itertools
import json
import os
import urllib.error
import urllib.request

_ids = itertools.count(1)


class ConnectorUnavailable(Exception):
    """Not configured or unreachable: the task is BLOCKED and an exception is recorded."""


class MCPClient:
    def __init__(self, name: str, url: str | None, token: str | None, timeout: float = 30.0, opener=None,
                 extra_headers: dict | None = None):
        self.name = name
        self.extra_headers = {k: v for k, v in (extra_headers or {}).items() if v}
        self.url = url
        self.token = token
        self.timeout = timeout
        self._open = opener or urllib.request.urlopen
        self._session: str | None = None

    @property
    def configured(self) -> bool:
        return bool(self.url and self.token)

    def _rpc(self, method: str, params: dict | None = None):
        if not self.configured:
            raise ConnectorUnavailable(f"{self.name}: chưa cấu hình URL/khoá")
        body = json.dumps({"jsonrpc": "2.0", "id": next(_ids), "method": method, "params": params or {}}).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                   "Authorization": f"Bearer {self.token}"}
        headers.update(self.extra_headers)
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        req = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
        try:
            with self._open(req, timeout=self.timeout) as resp:
                sid = resp.headers.get("Mcp-Session-Id") if hasattr(resp, "headers") else None
                if sid:
                    self._session = sid
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            raise ConnectorUnavailable(f"{self.name}: HTTP {e.code}") from e
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise ConnectorUnavailable(f"{self.name}: {e}") from e
        if raw.lstrip().startswith("event:") or raw.lstrip().startswith("data:"):
            datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
            raw = datas[-1] if datas else "{}"
        msg = json.loads(raw or "{}")
        if "error" in msg:
            raise RuntimeError(f"{self.name}: {msg['error'].get('message')}")
        return msg.get("result")

    def initialize(self):
        return self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "minmin-corporation", "version": "0.1.0"}})

    def list_tools(self) -> list[str]:
        r = self._rpc("tools/list") or {}
        return [t["name"] for t in r.get("tools", [])]

    def call(self, tool: str, arguments: dict) -> str:
        r = self._rpc("tools/call", {"name": tool, "arguments": arguments}) or {}
        parts = [c.get("text", "") for c in r.get("content", []) if c.get("type") == "text"]
        if r.get("isError"):
            raise RuntimeError(f"{self.name}.{tool}: {' '.join(parts)[:500]}")
        return "\n".join(parts)


def _read_token(env_key: str, file_env: str) -> str | None:
    tok = os.environ.get(env_key)
    if tok:
        return tok.strip()
    p = os.environ.get(file_env)
    if p and os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    return None


def minmin_os(opener=None) -> MCPClient:
    base = os.environ.get("MMC_OS_URL", "").rstrip("/")
    return MCPClient("MinMin OS", f"{base}/hub/mcp" if base else None,
                     _read_token("MMC_OS_HUB_TOKEN", "MMC_OS_HUB_TOKEN_FILE"), opener=opener,
                     # The hub picks the brain from X-MinMin-Vault and caps permissions by X-MinMin-Mode.
                     # Default 'safe': least privilege (minmin_task needs safe; outside writes stay blocked).
                     extra_headers={"X-MinMin-Vault": os.environ.get("MMC_OS_BRAIN_DIR", ""),
                                    "X-MinMin-Mode": os.environ.get("MMC_OS_MODE", "safe")})


def minmin_office(opener=None) -> MCPClient:
    base = os.environ.get("MMC_OFFICE_URL", "").rstrip("/")
    return MCPClient("MinMin Office", f"{base}/mcp" if base else None,
                     _read_token("MMC_OFFICE_TOKEN", "MMC_OFFICE_TOKEN_FILE"), opener=opener)


# Business platform connectors. None of these are configured from code: each needs the owner's
# account and the platform's approval. Listed so the runtime can report exactly what is missing.
BUSINESS_CONNECTORS = {
    "facebook_pages": "Facebook Page + Messenger (qua MinMin OS meta-pages-graph hoặc Pancake)",
    "facebook_ads": "Facebook Ads (MinMin OS doi-ads / meta-ads-graph)",
    "pancake_pos": "Pancake POS (MinMin OS / Office connector)",
    "tiktok_shop": "TikTok Shop Partner API (cần sàn duyệt app)",
    "tiktok_affiliate": "TikTok Shop Affiliate (cần tài khoản creator)",
    "shopee_shop": "Shopee Open Platform (cần sàn duyệt app)",
    "shopee_affiliate": "Shopee Affiliate (cần tài khoản affiliate)",
    "youtube": "YouTube channel",
    "website": "Website + analytics",
    "payment_gateway": "Cổng thu tiền (Casso/SePay) cho sản phẩm số",
}


def connector_status() -> dict:
    """Which connectors are configured right now (env presence only, no secrets returned)."""
    out = {"minmin_os": minmin_os().configured, "minmin_office": minmin_office().configured}
    for k in BUSINESS_CONNECTORS:
        out[k] = bool(os.environ.get(f"MMC_CONN_{k.upper()}"))
    return out
