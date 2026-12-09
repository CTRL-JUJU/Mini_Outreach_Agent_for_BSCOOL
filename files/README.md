# Mini Outreach Agent

An AI agent that finds potential sellers for a brand, scores each from 1 to 10, and drafts a first outreach email. A person reviews everything in a web dashboard (approve, reject, edit, add a note) before anything would be sent. **The project never sends emails. It stops at drafts.**

## Stack
- **Frontend:** Next.js, React, TypeScript, Tailwind CSS (review dashboard)
- **Backend:** Python, FastAPI, Pydantic (agent and REST API)
- **AI:** Google Gemini API with Google Search grounding (free tier)
- **Storage:** plain JSON files, no database

## How it works
1. `settings.json` holds the brand, country and customer type. Change it to retarget the agent. No code changes needed.
2. The agent searches the web, then scores each company and writes a draft email. Pydantic validates the model output so malformed responses cannot crash the app.
3. The dashboard shows Pending, Approved, Edited and Rejected tabs, with inline email editing and a reviewer note.
4. Your choices are saved to `data/decisions.json`. On the next run the agent reads them (approvals, rejections, edits, notes) and adapts, and it skips companies you already reviewed.

## Run it
Backend:
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add your free key from aistudio.google.com
uvicorn main:app --reload
```
Frontend (new terminal):
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:3000 and click **Run agent**. Set `"mock_mode": true` in `settings.json` to try the UI with sample data and no API key.

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/settings` | Display fields from settings |
| GET | `/api/leads` | Leads with review status |
| POST | `/api/run` | Run the agent |
| PUT | `/api/decisions` | Save approve or reject, edits and note |

Sample output formats are in `examples/`.
