"""Multi-tier memory / Second Brain with provenance, confidence, versions and access control.

Tiers: 1 agent, 2 team, 3 department, 4 project, 5 company, 6 business KB, 7 technical KB,
8 verified experience. Inference is stored as `hypothesis` with low confidence and is never
promoted to tier 8 without independent verification.
"""
from __future__ import annotations

from pathlib import Path

from .db import DB, now
from .governance import Governance

TIERS = {1: "agent", 2: "team", 3: "department", 4: "project", 5: "company", 6: "business_kb",
         7: "technical_kb", 8: "verified_experience"}
KINDS = {"fact", "hypothesis", "lesson", "playbook", "skill", "decision", "observation"}


class Memory:
    def __init__(self, db: DB, gov: Governance):
        self.db = db
        self.gov = gov

    def _scopes_for(self, agent_id: str) -> dict[int, set]:
        a = self.db.one("SELECT id, department, manager FROM agents WHERE id=?", (agent_id,))
        if not a:
            return {}
        team = a["manager"] or a["id"]
        return {1: {a["id"]}, 2: {team, a["id"]}, 3: {a["department"]}, 5: {"company"}, 6: {"company"},
                7: {"company"}, 8: {"company"}}

    def can_read(self, agent_id: str, tier: int, scope: str) -> bool:
        if agent_id in ("OWNER", "SYSTEM"):
            return True
        if tier == 4:  # project memory: agent must have a task in that goal
            return bool(self.db.one("SELECT 1 FROM tasks WHERE goal=? AND (assignee=? OR reviewer=?) LIMIT 1",
                                    (scope, agent_id, agent_id)))
        return scope in self._scopes_for(agent_id).get(tier, set())

    def write(self, author: str, tier: int, scope: str, kind: str, content: str, source: str,
              confidence: float = 0.5, sensitive: bool = False) -> int:
        if tier not in TIERS or kind not in KINDS:
            raise ValueError("bad tier/kind")
        if not source:
            raise ValueError("memory needs a source")
        if tier == 8:
            raise PermissionError("tier 8 only via verify()")
        if author not in ("OWNER", "SYSTEM") and tier in (1, 2, 3) and not self.can_read(author, tier, scope):
            raise PermissionError("cannot write outside own scope")
        if kind == "hypothesis":
            confidence = min(confidence, 0.5)
        self.gov.check(author, "memory_write", f"{tier}:{scope}", {"kind": kind})
        cur = self.db.x("INSERT INTO memories(tier,scope,author,kind,content,source,confidence,sensitive,created_at) "
                        "VALUES(?,?,?,?,?,?,?,?,?)", (tier, scope, author, kind, content, source, confidence,
                                                      1 if sensitive else 0, now()))
        return cur.lastrowid

    def read(self, reader: str, tier: int, scope: str, include_sensitive: bool = False):
        if not self.can_read(reader, tier, scope):
            self.gov.audit(reader, "memory_read", f"{tier}:{scope}", {}, "GREEN", "denied:acl")
            raise PermissionError(f"{reader} cannot read tier {tier} scope {scope}")
        q = "SELECT * FROM memories WHERE tier=? AND scope=? AND superseded_by IS NULL"
        if not (include_sensitive and reader in ("OWNER", "SYSTEM")):
            q += " AND sensitive=0"
        return self.db.q(q + " ORDER BY confidence DESC, id DESC", (tier, scope))

    def supersede(self, author: str, mem_id: int, new_content: str, source: str) -> int:
        old = self.db.one("SELECT * FROM memories WHERE id=?", (mem_id,))
        new_id = self.write(author, old["tier"], old["scope"], old["kind"], new_content, source, old["confidence"])
        self.db.x("UPDATE memories SET version=? WHERE id=?", (old["version"] + 1, new_id))
        self.db.x("UPDATE memories SET superseded_by=? WHERE id=?", (new_id, mem_id))
        return new_id

    def verify(self, verifier: str, mem_id: int, evidence: str) -> int:
        """Promote a lesson/fact to tier 8 after INDEPENDENT verification."""
        m = self.db.one("SELECT * FROM memories WHERE id=?", (mem_id,))
        if not m:
            raise KeyError(mem_id)
        if m["author"] == verifier:
            raise PermissionError("author cannot verify own memory")
        if m["kind"] == "hypothesis":
            raise ValueError("hypotheses need an experiment first")
        if not evidence:
            raise ValueError("verification needs evidence")
        cur = self.db.x("INSERT INTO memories(tier,scope,author,kind,content,source,confidence,verified,created_at) "
                        "VALUES(8,'company',?,?,?,?,?,1,?)", (m["author"], m["kind"], m["content"],
                                                             f"verified_by:{verifier}; evidence:{evidence}; from:{mem_id}",
                                                             max(m["confidence"], 0.9), now()))
        self.db.x("UPDATE memories SET verified=1 WHERE id=?", (mem_id,))
        self.gov.audit(verifier, "memory_verify", str(mem_id), {"evidence": evidence}, "GREEN", "allow")
        return cur.lastrowid

    def export_second_brain(self, agent_id: str, root: str | Path) -> Path:
        """Obsidian/MinMin-OS compatible vault per agent: memory/MEMORY.md + facts/*.md."""
        root = Path(root) / agent_id
        facts = root / "memory" / "facts"
        facts.mkdir(parents=True, exist_ok=True)
        rows = self.db.q("SELECT * FROM memories WHERE tier=1 AND scope=? AND superseded_by IS NULL ORDER BY id", (agent_id,))
        index = [f"# Second Brain {agent_id}", ""]
        for m in rows:
            name = f"m{m['id']:06d}.md"
            (facts / name).write_text(
                f"---\ntype: {m['kind']}\nsource: {m['source']}\nconfidence: {m['confidence']}\n"
                f"verified: {bool(m['verified'])}\nversion: {m['version']}\n---\n{m['content']}\n", encoding="utf-8")
            index.append(f"- [{m['kind']}] {m['content'][:80]} ([[facts/{name[:-3]}]])")
        (root / "memory" / "MEMORY.md").write_text("\n".join(index) + "\n", encoding="utf-8")
        return root
