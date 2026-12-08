"""Persistência SQLite didática; compartilhada por um único worker (lab)."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

DB_PATH = os.getenv("DB_PATH", "/tmp/mcp-lab.db")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS requests (
              id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
              principal TEXT NOT NULL, dataset_id TEXT NOT NULL,
              justification TEXT NOT NULL, status TEXT NOT NULL,
              decision TEXT, approver TEXT, failure TEXT,
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS grants (
              id TEXT PRIMARY KEY, request_id TEXT NOT NULL,
              principal TEXT NOT NULL, dataset_id TEXT NOT NULL,
              created_at TEXT NOT NULL, UNIQUE(principal, dataset_id)
            );
            CREATE TABLE IF NOT EXISTS audit (
              id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL,
              action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL
            );
        """)


def record(con, req_id: str, action: str, details: dict | None = None):
    con.execute("INSERT INTO audit(request_id,action,details,created_at) VALUES(?,?,?,?)",
                (req_id, action, json.dumps(details or {}, ensure_ascii=False), utc_now()))


def create_request(payload, key: str) -> tuple[dict, bool]:
    init_db()
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        existing = con.execute("SELECT * FROM requests WHERE idempotency_key=?", (key,)).fetchone()
        if existing:
            return dict(existing), False
        req_id, now = str(uuid4()), utc_now()
        con.execute("""INSERT INTO requests
            (id,idempotency_key,principal,dataset_id,justification,status,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (req_id, key, payload.principal, payload.dataset_id, payload.justification, "RECEIVED", now, now))
        record(con, req_id, "request.created", payload.model_dump())
        return dict(con.execute("SELECT * FROM requests WHERE id=?", (req_id,)).fetchone()), True


def get_request(req_id: str) -> dict | None:
    init_db()
    with db() as con:
        r = con.execute("SELECT * FROM requests WHERE id=?", (req_id,)).fetchone()
        return dict(r) if r else None


def set_status(req_id: str, status: str, expected: tuple[str, ...], failure: str | None = None) -> bool:
    init_db()
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        current = con.execute("SELECT status FROM requests WHERE id=?", (req_id,)).fetchone()
        if not current or current["status"] not in expected:
            return False
        con.execute("UPDATE requests SET status=?, failure=?, updated_at=? WHERE id=?",
                    (status, failure, utc_now(), req_id))
        record(con, req_id, "status.changed", {"from": current["status"], "to": status, "failure": failure})
        return True


def record_decision(req_id: str, decision: str, approver: str) -> bool:
    init_db()
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        updated = con.execute("""UPDATE requests SET decision=?,approver=?,updated_at=?
            WHERE id=? AND status='WAITING_APPROVAL' AND decision IS NULL""",
            (decision, approver, utc_now(), req_id))
        if updated.rowcount != 1:
            return False
        record(con, req_id, "approval.decided", {"decision": decision, "approver": approver})
        return True


def grant_access(req_id: str) -> dict:
    """Autoriza novamente NO SERVIDOR, independentemente da decisão do worker."""
    from app.policy import DATASETS, evaluate

    init_db()
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT * FROM requests WHERE id=?", (req_id,)).fetchone()
        if row is None:
            raise ValueError("Solicitação não encontrada")
        req = dict(row)
        rule = evaluate(DATASETS.get(req["dataset_id"], {}).get("classification"))
        if not rule.allowed or req["status"] not in {"RUNNING", "WAITING_APPROVAL"}:
            raise ValueError("Concessão não autorizada: estado ou política inválida")
        if rule.requires_approval and req["decision"] != "approve":
            raise ValueError("Concessão não autorizada: aprovação humana ausente")
        existing = con.execute("SELECT * FROM grants WHERE principal=? AND dataset_id=?",
                               (req["principal"], req["dataset_id"])).fetchone()
        if existing:
            record(con, req_id, "grant.already_exists", {"grant_id": existing["id"]})
            return {"granted": True, "already_exists": True, "grant_id": existing["id"]}
        grant_id = str(uuid4())
        con.execute("INSERT INTO grants VALUES(?,?,?,?,?)",
                    (grant_id, req_id, req["principal"], req["dataset_id"], utc_now()))
        record(con, req_id, "grant.created", {"grant_id": grant_id})
        return {"granted": True, "already_exists": False, "grant_id": grant_id}


def get_grants(req_id: str) -> list[dict]:
    init_db()
    with db() as con:
        req = con.execute("SELECT principal,dataset_id FROM requests WHERE id=?", (req_id,)).fetchone()
        if not req:
            return []
        return [dict(row) for row in con.execute("SELECT * FROM grants WHERE principal=? AND dataset_id=?",
                    (req["principal"], req["dataset_id"]))]


def get_audit(req_id: str) -> list[dict]:
    init_db()
    with db() as con:
        return [dict(row) for row in con.execute("SELECT * FROM audit WHERE request_id=? ORDER BY id", (req_id,))]
