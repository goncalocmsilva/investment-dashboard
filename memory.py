"""memory.py - Camada 3: historico de conversa e snapshots (SQLite).

Tres tabelas: messages, portfolio_snapshots, events.
Sem base de dados externa - um unico ficheiro memory.db na pasta do projeto.
"""
import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.db")
PHILOSOPHY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "philosophy.md")


def _conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                conversation_id TEXT NOT NULL DEFAULT 'default'
            )"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                total_value REAL NOT NULL,
                total_gain_pct REAL,
                json_snapshot TEXT NOT NULL
            )"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                kind TEXT NOT NULL,
                payload TEXT
            )"""
        )


def save_message(role, content, conversation_id="default"):
    with _conn() as c:
        c.execute(
            "INSERT INTO messages (ts, role, content, conversation_id) VALUES (?,?,?,?)",
            (datetime.utcnow().isoformat(), role, content, conversation_id),
        )


def get_recent_messages(n=30, conversation_id="default"):
    with _conn() as c:
        rows = c.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
            (conversation_id, n),
        ).fetchall()
    return [{"role": r, "content": t} for r, t in reversed(rows)]


def count_messages(conversation_id="default"):
    with _conn() as c:
        return c.execute(
            "SELECT COUNT(*) FROM messages WHERE conversation_id=?", (conversation_id,)
        ).fetchone()[0]


def save_snapshot(portfolio, total_value, total_gain_pct):
    with _conn() as c:
        c.execute(
            "INSERT INTO portfolio_snapshots (ts, total_value, total_gain_pct, json_snapshot) VALUES (?,?,?,?)",
            (datetime.utcnow().isoformat(), total_value, total_gain_pct, json.dumps(portfolio)),
        )


def get_snapshots():
    with _conn() as c:
        rows = c.execute(
            "SELECT ts, total_value, total_gain_pct FROM portfolio_snapshots ORDER BY id ASC"
        ).fetchall()
    return [{"ts": ts, "total_value": tv, "total_gain_pct": tg} for ts, tv, tg in rows]


def count_snapshots():
    with _conn() as c:
        return c.execute("SELECT COUNT(*) FROM portfolio_snapshots").fetchone()[0]


def snapshot_hoje():
    """True se ja existe um snapshot com a data de hoje."""
    hoje = datetime.utcnow().date().isoformat()
    with _conn() as c:
        r = c.execute(
            "SELECT COUNT(*) FROM portfolio_snapshots WHERE substr(ts,1,10)=?", (hoje,)
        ).fetchone()
    return (r[0] if r else 0) > 0


def snapshot_diario(portfolio, total_value, total_gain_pct):
    """Grava no maximo UM snapshot por dia. Devolve True se gravou agora."""
    if snapshot_hoje():
        return False
    save_snapshot(portfolio, total_value, total_gain_pct)
    log_event("snapshot_automatico", {"total": total_value})
    return True


def clear_conversation(conversation_id="default"):
    with _conn() as c:
        c.execute("DELETE FROM messages WHERE conversation_id=?", (conversation_id,))


def log_event(kind, payload=None):
    with _conn() as c:
        c.execute(
            "INSERT INTO events (ts, kind, payload) VALUES (?,?,?)",
            (datetime.utcnow().isoformat(), kind, json.dumps(payload) if payload else None),
        )


def last_activity():
    with _conn() as c:
        row = c.execute("SELECT ts FROM messages ORDER BY id DESC LIMIT 1").fetchone()
    return row[0] if row else None


def load_philosophy():
    if os.path.exists(PHILOSOPHY_PATH):
        with open(PHILOSOPHY_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "(philosophy.md nao encontrado)"


_BASE = os.path.dirname(os.path.abspath(__file__))
INVESTOR_MEMORY = os.path.join(_BASE, "investor-os", "memory.md")
CHECKLIST = os.path.join(_BASE, "investor-os", "checklist-pre-compra.md")


def _read(path, fallback=""):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    return fallback


def load_investor_memory(limite=14000):
    """memory.md do investor-os: historico de decisoes, padroes e desvios.

    E o que faz o advisor lembrar-se do que ja discutimos - sem isto ele so
    conhece as regras, nao a historia.
    """
    txt = _read(INVESTOR_MEMORY, "(memory.md nao encontrado)")
    return txt if len(txt) <= limite else txt[:limite] + "\n\n[...truncado]"


def load_checklist():
    return _read(CHECKLIST, "")
