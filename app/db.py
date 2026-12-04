from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_LOCK = threading.RLock()


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: Path) -> None:
    with _LOCK, connect(path) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            checkout_id TEXT NOT NULL UNIQUE,
            session_hash TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS issues (
            id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            issue_type TEXT NOT NULL,
            note TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(order_id) REFERENCES orders(id)
        );
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event TEXT NOT NULL,
            session_hash TEXT NOT NULL,
            order_id TEXT,
            metadata_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS carts (
            session_hash TEXT PRIMARY KEY,
            items_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS wallets (
            session_hash TEXT PRIMARY KEY,
            balance_cents INTEGER NOT NULL CHECK(balance_cents >= 0),
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS wallet_transactions (
            id TEXT PRIMARY KEY,
            session_hash TEXT NOT NULL,
            transaction_type TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            balance_after_cents INTEGER NOT NULL,
            description TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def audit(path: Path, event: str, session_hash: str, metadata: dict[str, Any] | None = None, order_id: str | None = None) -> None:
    with _LOCK, connect(path) as conn:
        conn.execute(
            "INSERT INTO audit_events(event,session_hash,order_id,metadata_json,created_at) VALUES(?,?,?,?,?)",
            (event, session_hash, order_id, json.dumps(metadata or {}, ensure_ascii=False), now_iso()),
        )


def save_order(path: Path, order: dict[str, Any]) -> None:
    with _LOCK, connect(path) as conn:
        conn.execute(
            "INSERT INTO orders(id,checkout_id,session_hash,payload_json,status,created_at) VALUES(?,?,?,?,?,?)",
            (order["id"], order["checkout_id"], order["session_hash"], json.dumps(order["payload"], ensure_ascii=False), order["status"], now_iso()),
        )


def update_order_status(path: Path, order_id: str, status: str, payload: dict[str, Any] | None = None) -> None:
    with _LOCK, connect(path) as conn:
        if payload is None:
            conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
        else:
            conn.execute("UPDATE orders SET status=?, payload_json=? WHERE id=?", (status, json.dumps(payload, ensure_ascii=False), order_id))


def get_order(path: Path, order_id: str, session_hash: str | None = None) -> dict[str, Any] | None:
    with _LOCK, connect(path) as conn:
        query = "SELECT * FROM orders WHERE id=?"
        args: tuple[Any, ...] = (order_id,)
        if session_hash:
            query += " AND session_hash=?"
            args += (session_hash,)
        row = conn.execute(query, args).fetchone()
        if not row:
            return None
        result = dict(row)
        result["payload"] = json.loads(result.pop("payload_json"))
        return result


def list_orders(path: Path, session_hash: str) -> list[dict[str, Any]]:
    with _LOCK, connect(path) as conn:
        rows = conn.execute("SELECT * FROM orders WHERE session_hash=? ORDER BY created_at DESC LIMIT 30", (session_hash,)).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["payload"] = json.loads(item.pop("payload_json"))
            result.append(item)
        return result


def add_issue(path: Path, issue: dict[str, Any]) -> None:
    with _LOCK, connect(path) as conn:
        conn.execute(
            "INSERT INTO issues(id,order_id,issue_type,note,status,created_at) VALUES(?,?,?,?,?,?)",
            (issue["id"], issue["order_id"], issue["issue_type"], issue["note"], "OPEN_REQUEST_ONLY", now_iso()),
        )


def list_issues(path: Path, order_id: str) -> list[dict[str, Any]]:
    with _LOCK, connect(path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM issues WHERE order_id=? ORDER BY created_at DESC", (order_id,)).fetchall()]


# Demo wallet credit is fictional test value. No bank account or card is charged.
DEMO_INITIAL_BALANCE_CENTS = 10000


def get_cart(path: Path, session_hash: str) -> list[dict[str, Any]]:
    with _LOCK, connect(path) as conn:
        row = conn.execute("SELECT items_json FROM carts WHERE session_hash=?", (session_hash,)).fetchone()
        return json.loads(row["items_json"]) if row else []


def set_cart(path: Path, session_hash: str, items: list[dict[str, Any]]) -> None:
    with _LOCK, connect(path) as conn:
        conn.execute(
            "INSERT INTO carts(session_hash,items_json,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(session_hash) DO UPDATE SET items_json=excluded.items_json,updated_at=excluded.updated_at",
            (session_hash, json.dumps(items, ensure_ascii=False), now_iso()),
        )


def ensure_wallet(path: Path, session_hash: str) -> dict[str, Any]:
    with _LOCK, connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT balance_cents FROM wallets WHERE session_hash=?", (session_hash,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO wallets(session_hash,balance_cents,updated_at) VALUES(?,?,?)",
                (session_hash, DEMO_INITIAL_BALANCE_CENTS, now_iso()),
            )
            conn.execute(
                "INSERT INTO wallet_transactions(id,session_hash,transaction_type,amount_cents,balance_after_cents,description,created_at) VALUES(?,?,?,?,?,?,?)",
                ("wtx_demo_" + session_hash[:18], session_hash, "demo_credit", DEMO_INITIAL_BALANCE_CENTS,
                 DEMO_INITIAL_BALANCE_CENTS, "საწყისი სატესტო კრედიტი — რეალური ფული არ არის", now_iso()),
            )
            balance = DEMO_INITIAL_BALANCE_CENTS
        else:
            balance = int(row["balance_cents"])
        return {"balance_gel": round(balance / 100, 2), "currency": "GEL", "mode": "mock_wallet"}


def get_wallet(path: Path, session_hash: str) -> dict[str, Any]:
    ensure_wallet(path, session_hash)
    with _LOCK, connect(path) as conn:
        row = conn.execute("SELECT balance_cents,updated_at FROM wallets WHERE session_hash=?", (session_hash,)).fetchone()
        txs = conn.execute(
            "SELECT id,transaction_type,amount_cents,balance_after_cents,description,created_at "
            "FROM wallet_transactions WHERE session_hash=? ORDER BY created_at DESC LIMIT 20", (session_hash,)
        ).fetchall()
        return {
            "balance_gel": round(int(row["balance_cents"]) / 100, 2),
            "currency": "GEL", "mode": "mock_wallet", "updated_at": row["updated_at"],
            "transactions": [{
                "id": tx["id"], "type": tx["transaction_type"],
                "amount_gel": round(int(tx["amount_cents"]) / 100, 2),
                "balance_after_gel": round(int(tx["balance_after_cents"]) / 100, 2),
                "description": tx["description"], "created_at": tx["created_at"],
            } for tx in txs],
            "notice": "ეს არის სიმულირებული სატესტო საფულე. ბალანსს რეალური ფულადი ღირებულება არ აქვს.",
        }


def _wallet_transaction(path: Path, session_hash: str, amount_cents: int, transaction_type: str, description: str) -> dict[str, Any] | None:
    if amount_cents <= 0:
        raise ValueError("Wallet amount must be positive")
    with _LOCK, connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT balance_cents FROM wallets WHERE session_hash=?", (session_hash,)).fetchone()
        if row is None:
            conn.execute("INSERT INTO wallets(session_hash,balance_cents,updated_at) VALUES(?,?,?)", (session_hash, DEMO_INITIAL_BALANCE_CENTS, now_iso()))
            balance = DEMO_INITIAL_BALANCE_CENTS
        else:
            balance = int(row["balance_cents"])
        if transaction_type == "purchase" and balance < amount_cents:
            return None
        new_balance = balance + amount_cents if transaction_type != "purchase" else balance - amount_cents
        conn.execute("UPDATE wallets SET balance_cents=?,updated_at=? WHERE session_hash=?", (new_balance, now_iso(), session_hash))
        txid = "wtx_" + __import__("secrets").token_urlsafe(10)
        conn.execute(
            "INSERT INTO wallet_transactions(id,session_hash,transaction_type,amount_cents,balance_after_cents,description,created_at) VALUES(?,?,?,?,?,?,?)",
            (txid, session_hash, transaction_type, amount_cents, new_balance, description, now_iso()),
        )
        return {"transaction_id": txid, "balance_gel": round(new_balance / 100, 2)}


def add_wallet_credit(path: Path, session_hash: str, amount_cents: int) -> dict[str, Any]:
    result = _wallet_transaction(path, session_hash, amount_cents, "demo_topup", "სატესტო ბალანსის დამატება — რეალური თანხა არ ჩამოჭრილა")
    assert result is not None
    return result


def charge_wallet(path: Path, session_hash: str, amount_cents: int, description: str) -> dict[str, Any] | None:
    return _wallet_transaction(path, session_hash, amount_cents, "purchase", description)


def refund_wallet_charge(path: Path, session_hash: str, amount_cents: int, description: str) -> dict[str, Any]:
    result = _wallet_transaction(path, session_hash, amount_cents, "demo_reversal", description)
    assert result is not None
    return result
