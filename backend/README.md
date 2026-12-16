# JARVIS local backend

This is an optional PC-side backend foundation. It connects to a locally running Ollama server and stores memories in SQLite.

## Requirements
- Python 3.10+
- Ollama installed and running
- A model downloaded in Ollama (default: `llama3.2:3b`)

## Start
From this directory:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.2:3b
uvicorn app:app --host 127.0.0.1 --port 8787
```

API health: `http://127.0.0.1:8787/api/health`

## API
- `POST /api/chat` — sends a prompt to the local model and includes recent saved memories.
- `GET/POST /api/memories` — list or save local memories.
- `DELETE /api/memories/{id}` — delete a memory.
- `GET/POST /api/approvals` — list or queue an action for review.
- `POST /api/approvals/{id}/decision` — approve/reject a queued request. A decision does not execute the action.

## Safety and limitations
- Server binds to loopback by default; keep it that way unless you understand network security.
- Do not expose the API directly to the internet. There is no user authentication in this starter.
- The approval queue is a record/review mechanism only; no external action executor is connected.
- Memory is stored on the PC running this service and is not yet synchronized with the browser dashboard.
- Model quality and speed depend on your computer and selected Ollama model.
- The static GitHub Pages dashboard does not automatically connect to this local API yet. A secure bridge and explicit pairing flow are required before connecting a remote phone.
