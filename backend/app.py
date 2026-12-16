from __future__ import annotations

import json
import os
import sqlite3
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("JARVIS_DB", ROOT / "jarvis_memory.sqlite3"))
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
MAX_MEMORY_CONTEXT = 12

app = FastAPI(title="JARVIS Local API", version="0.2.0")
# Localhost-only defaults. Change deliberately only when you understand the network exposure.
allowed_origins = [x.strip() for x in os.getenv("JARVIS_ALLOWED_ORIGINS", "http://127.0.0.1:8080,http://localhost:8080").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS memories (
            id TEXT PRIMARY KEY, content TEXT NOT NULL, created_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS approvals (
            id TEXT PRIMARY KEY, action TEXT NOT NULL, details TEXT NOT NULL,
            status TEXT NOT NULL, created_at TEXT NOT NULL, decided_at TEXT
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
            content TEXT NOT NULL, created_at TEXT NOT NULL
        )""")
        conn.commit()


init_db()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=6000)


class MemoryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class ApprovalRequest(BaseModel):
    action: str = Field(min_length=1, max_length=120)
    details: str = Field(min_length=1, max_length=3000)


class ApprovalDecision(BaseModel):
    decision: Literal["approved", "rejected"]


def now():
    return datetime.now(timezone.utc).isoformat()


def ollama_generate(prompt: str) -> str:
    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.5}
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL.rstrip("/") + "/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
            return str(data.get("response", "")).strip()
    except urllib.error.URLError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Local model is not reachable. Start Ollama and pull model '{OLLAMA_MODEL}'."
        ) from exc
    except (TimeoutError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail="The local model did not return a valid response.") from exc


@app.get("/api/health")
def health():
    model_ready = False
    try:
        req = urllib.request.Request(OLLAMA_URL.rstrip("/") + "/api/tags")
        with urllib.request.urlopen(req, timeout=2) as response:
            model_ready = response.status == 200
    except Exception:
        pass
    return {
        "status": "ready",
        "model_runtime": "ollama",
        "model": OLLAMA_MODEL,
        "model_runtime_reachable": model_ready,
        "memory_database": str(DB_PATH.name),
    }


@app.get("/api/memories")
def list_memories():
    with db() as conn:
        rows = conn.execute("SELECT id, content, created_at FROM memories ORDER BY created_at DESC").fetchall()
    return {"items": [dict(row) for row in rows]}


@app.post("/api/memories")
def save_memory(body: MemoryRequest):
    memory_id = str(uuid.uuid4())
    with db() as conn:
        conn.execute(
            "INSERT INTO memories(id, content, created_at) VALUES (?, ?, ?)",
            (memory_id, body.content.strip(), now()),
        )
        conn.commit()
    return {"id": memory_id, "content": body.content.strip(), "saved": True}


@app.delete("/api/memories/{memory_id}")
def delete_memory(memory_id: str):
    with db() as conn:
        cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True}


@app.post("/api/chat")
def chat(body: ChatRequest):
    with db() as conn:
        rows = conn.execute(
            "SELECT content FROM memories ORDER BY created_at DESC LIMIT ?",
            (MAX_MEMORY_CONTEXT,),
        ).fetchall()
        conn.execute(
            "INSERT INTO conversations(role, content, created_at) VALUES (?, ?, ?)",
            ("user", body.message.strip(), now()),
        )
        conn.commit()

    memory_text = "\n".join(f"- {row['content']}" for row in rows) or "- No saved memories."
    prompt = (
        "You are JARVIS, a helpful personal assistant. Be clear and honest. "
        "Never claim you performed an external action unless a tool confirms it. "
        "Ask for explicit approval before publishing, sending messages, deleting data, "
        "making purchases, or performing other consequential actions.\n\n"
        f"User memories:\n{memory_text}\n\n"
        f"User message: {body.message.strip()}\n\nJARVIS:"
    )
    answer = ollama_generate(prompt)
    with db() as conn:
        conn.execute(
            "INSERT INTO conversations(role, content, created_at) VALUES (?, ?, ?)",
            ("assistant", answer, now()),
        )
        conn.commit()
    return {"reply": answer, "model": OLLAMA_MODEL, "memory_items_used": len(rows)}


@app.get("/api/approvals")
def list_approvals():
    with db() as conn:
        rows = conn.execute(
            "SELECT id, action, details, status, created_at, decided_at FROM approvals ORDER BY created_at DESC"
        ).fetchall()
    return {"items": [dict(row) for row in rows]}


@app.post("/api/approvals")
def create_approval(body: ApprovalRequest):
    approval_id = str(uuid.uuid4())
    with db() as conn:
        conn.execute(
            "INSERT INTO approvals(id, action, details, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
            (approval_id, body.action.strip(), body.details.strip(), now()),
        )
        conn.commit()
    return {"id": approval_id, "status": "pending", "note": "No action is executed by this approval queue."}


@app.post("/api/approvals/{approval_id}/decision")
def decide_approval(approval_id: str, body: ApprovalDecision):
    with db() as conn:
        row = conn.execute("SELECT status FROM approvals WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Approval request not found")
        if row["status"] != "pending":
            raise HTTPException(status_code=409, detail="This request has already been decided")
        conn.execute(
            "UPDATE approvals SET status = ?, decided_at = ? WHERE id = ?",
            (body.decision, now(), approval_id),
        )
        conn.commit()
    return {"id": approval_id, "status": body.decision, "executed": False}


from fastapi.responses import FileResponse


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(ROOT.parent / "index.html")


@app.get("/manifest.webmanifest", include_in_schema=False)
def web_manifest():
    return FileResponse(ROOT.parent / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(ROOT.parent / "sw.js", media_type="application/javascript")
