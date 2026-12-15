"""Software Factory, end to end, through tools that already exist:

request -> spec task (MinMin OS brain writes a PRD) -> build task (MinMin OS coding brain, e.g. Claude
Code, opens a branch/PR in the target repo) -> CI gate (GitHub check-runs read back for the branch)
-> App Registry `tested` -> release needs YELLOW approval.

No code is executed by Corporation itself; CI on GitHub is the independent tester.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .connectors import ConnectorUnavailable, _read_token


def request_app(corp, requester: str, app_id: str, name: str, need: str, repo: str, branch: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(r"[A-Za-z0-9_./-]+", branch):
        raise ValueError("bad repo or branch")
    corp.gov.check(requester, "plan", app_id, {"need": need})
    corp.apps.register(requester, app_id, name, need, repo, "0.1.0")
    spec = corp.goals.add_task(f"PRD: {name}", "os_delegate", goal="G-PLATFORM",
                               payload={"prompt": f"Viết PRD ngắn cho ứng dụng '{name}'. Nhu cầu: {need}. "
                                                  "Gồm mục tiêu, người dùng, chức năng, tiêu chí nghiệm thu đo được.",
                                        "mode": "auto", "app": app_id},
                               assignee="D16-001", reviewer="EXE-CTO", executor="minmin_os",
                               acceptance="PRD có tiêu chí nghiệm thu đo được")
    build = corp.goals.add_task(f"Build: {name}", "os_delegate", goal="G-PLATFORM", deps=[spec],
                                payload={"prompt": f"Theo PRD của '{name}', viết mã và test trong repo {repo} trên nhánh "
                                                   f"{branch}, mở PR. Không merge, không đụng main.",
                                         "mode": "auto", "app": app_id, "action": "sandbox_build"},
                                assignee="D16-002", reviewer="D16-004", executor="minmin_os",
                                acceptance=f"PR từ nhánh {branch} có test")
    ci = corp.goals.add_task(f"CI gate: {name}", "ci_check", goal="G-PLATFORM", deps=[build],
                             payload={"repo": repo, "ref": branch, "app": app_id},
                             assignee="D16-004", reviewer="D20-003", executor="github", max_attempts=24)
    return {"app": app_id, "tasks": [spec, build, ci]}


def ci_check(corp, task, opener=None) -> dict:
    """Read GitHub check-runs for repo@ref. Pending -> raise (retry with backoff); red -> failing; green -> tested."""
    p = task["payload"]
    tok = _read_token("MMC_GITHUB_TOKEN", "MMC_GITHUB_TOKEN_FILE")
    api = os.environ.get("MMC_GITHUB_API", "https://api.github.com").rstrip("/")
    if not tok:
        raise ConnectorUnavailable("Chưa có MMC_GITHUB_TOKEN (quyền đọc checks) để đọc kết quả CI")
    req = urllib.request.Request(f"{api}/repos/{p['repo']}/commits/{p['ref']}/check-runs?per_page=100",
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=30) as r:
            runs = json.loads(r.read().decode()).get("check_runs", [])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise RuntimeError(f"chưa có nhánh {p['ref']} hoặc chưa có CI")
        raise ConnectorUnavailable(f"GitHub HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise ConnectorUnavailable(f"GitHub: {e}") from e
    if not runs:
        raise RuntimeError("chưa có check run")
    if any(r["status"] != "completed" for r in runs):
        raise RuntimeError("CI đang chạy")
    passed = sum(1 for r in runs if r["conclusion"] in ("success", "neutral", "skipped"))
    failed = len(runs) - passed
    corp.apps.record_tests(p["app"], passed, failed)
    return {"ok": failed == 0, "passed": passed, "failed": failed, **({"error": "CI đỏ"} if failed else {})}
