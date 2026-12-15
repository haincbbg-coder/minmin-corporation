"""MINCOIN (MNC): internal unit of account. Double entry, hash-chained, HMAC-signed.

MNC is NOT a crypto asset and has no cash value. Only the Central Bank mints, and only
through a governed `mnc_mint` action. No API edits balances directly.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import uuid
from pathlib import Path

from .db import DB, dumps, now
from .governance import Governance

CENTRAL_BANK = "CB"
TREASURY = "TREASURY"
SINK = "SINK"  # resource consumption (AI usage etc.) leaves circulation here


class LedgerError(Exception):
    pass


class Ledger:
    def __init__(self, db: DB, gov: Governance, key_path: str | Path | None = None):
        self.db = db
        self.gov = gov
        self.key = self._load_key(key_path)
        for acc, kind in ((CENTRAL_BANK, "central_bank"), (TREASURY, "treasury"), (SINK, "sink")):
            self.db.x("INSERT OR IGNORE INTO accounts(id,kind) VALUES(?,?)", (acc, kind))

    @staticmethod
    def _load_key(key_path) -> bytes:
        env = os.environ.get("MMC_LEDGER_KEY")
        if env:
            return env.encode()
        if key_path is None:
            return b"test-only-key"
        p = Path(key_path)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(secrets.token_hex(32))
            try:
                os.chmod(p, 0o600)
            except OSError:
                pass
        return p.read_text().strip().encode()

    def open_account(self, acc_id: str, kind: str, owner: str | None = None):
        self.db.x("INSERT OR IGNORE INTO accounts(id,kind,owner) VALUES(?,?,?)", (acc_id, kind, owner))

    def balance(self, acc_id: str) -> int:
        r = self.db.one("SELECT balance FROM accounts WHERE id=?", (acc_id,))
        return r["balance"] if r else 0

    def _post(self, kind, debit, credit, amount, memo, ref, actor):
        if not isinstance(amount, int) or amount <= 0:
            raise LedgerError("amount must be a positive integer")
        if debit == credit:
            raise LedgerError("debit == credit")
        with self.db.tx() as c:
            d = c.execute("SELECT * FROM accounts WHERE id=?", (debit,)).fetchone()
            cr = c.execute("SELECT * FROM accounts WHERE id=?", (credit,)).fetchone()
            if not d or not cr:
                raise LedgerError("unknown account")
            if d["frozen"] or cr["frozen"]:
                raise LedgerError("account frozen")
            if debit != CENTRAL_BANK and d["balance"] < amount:
                raise LedgerError(f"insufficient funds in {debit}")
            last = c.execute("SELECT hash FROM ledger ORDER BY seq DESC LIMIT 1").fetchone()
            prev = last["hash"] if last else "GENESIS"
            tx_id = "TX-" + uuid.uuid4().hex[:12]
            at = now()
            body = dumps([tx_id, kind, debit, credit, amount, memo, ref, actor, at, prev])
            h = hashlib.sha256(body.encode()).hexdigest()
            sig = hmac.new(self.key, h.encode(), hashlib.sha256).hexdigest()
            c.execute("INSERT INTO ledger(tx_id,kind,debit,credit,amount,memo,ref,actor,at,prev_hash,hash,sig) "
                      "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (tx_id, kind, debit, credit, amount, memo, ref, actor, at, prev, h, sig))
            c.execute("UPDATE accounts SET balance=balance-? WHERE id=?", (amount, debit))
            c.execute("UPDATE accounts SET balance=balance+? WHERE id=?", (amount, credit))
        return tx_id

    # ---------- governed operations ----------
    def mint(self, actor: str, amount: int, memo: str, approval_id: str | None = None) -> str:
        """Central bank issues MNC into the treasury. YELLOW: needs CFO + control approval (or owner)."""
        self.gov.check(actor, "mnc_mint", TREASURY, {"amount": amount, "memo": memo}, approval_id)
        return self._post("mint", CENTRAL_BANK, TREASURY, amount, memo, approval_id, actor)

    def allocate_budget(self, actor: str, dept: str, amount: int, period: str, approval_id=None) -> str:
        acc = f"B-{dept}"
        self.open_account(acc, "department_budget", dept)
        self.gov.check(actor, "mnc_budget_allocate", acc, {"amount": amount, "period": period}, approval_id)
        return self._post("budget", TREASURY, acc, amount, f"Ngân sách {dept} {period}", period, actor)

    def pay(self, actor: str, from_acc: str, to_acc: str, amount: int, kind: str, memo: str, ref: str) -> str:
        """Internal payments: payroll, rewards, internal services. Called only by trusted modules."""
        if kind not in ("salary", "reward", "internal_service", "training", "initiative"):
            raise LedgerError("bad payment kind")
        return self._post(kind, from_acc, to_acc, amount, memo, ref, actor)

    def spend_resource(self, actor: str, wallet_or_budget: str, amount: int, memo: str, ref: str) -> str:
        """Consume MNC for AI/compute usage (internal accounting only, never real money)."""
        return self._post("resource_spend", wallet_or_budget, SINK, amount, memo, ref, actor)

    # ---------- integrity ----------
    def verify(self) -> dict:
        prev = "GENESIS"
        bal: dict[str, int] = {}
        n = 0
        for r in self.db.q("SELECT * FROM ledger ORDER BY seq"):
            body = dumps([r["tx_id"], r["kind"], r["debit"], r["credit"], r["amount"], r["memo"], r["ref"], r["actor"],
                          r["at"], prev])
            h = hashlib.sha256(body.encode()).hexdigest()
            if r["prev_hash"] != prev or h != r["hash"]:
                return {"ok": False, "reason": "hash_chain", "seq": r["seq"]}
            if not hmac.compare_digest(hmac.new(self.key, h.encode(), hashlib.sha256).hexdigest(), r["sig"]):
                return {"ok": False, "reason": "signature", "seq": r["seq"]}
            bal[r["debit"]] = bal.get(r["debit"], 0) - r["amount"]
            bal[r["credit"]] = bal.get(r["credit"], 0) + r["amount"]
            prev = h
            n += 1
        for a in self.db.q("SELECT id, balance FROM accounts"):
            if bal.get(a["id"], 0) != a["balance"]:
                return {"ok": False, "reason": "balance_mismatch", "account": a["id"]}
        if sum(bal.values()) != 0:
            return {"ok": False, "reason": "not_balanced"}
        return {"ok": True, "transactions": n, "supply": -bal.get(CENTRAL_BANK, 0), "burned": bal.get(SINK, 0)}

    def summary(self):
        return {"supply_issued": -self.balance(CENTRAL_BANK), "treasury": self.balance(TREASURY),
                "consumed": self.balance(SINK),
                "budgets": self.db.q("SELECT id, owner, balance FROM accounts WHERE kind='department_budget' ORDER BY id"),
                "wallets_total": (self.db.one("SELECT COALESCE(SUM(balance),0) s FROM accounts WHERE kind='wallet'") or {"s": 0})["s"]}
