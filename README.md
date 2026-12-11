# Mini Outreach Agent

An AI agent that finds potential retailers and distributors for a brand, scores each from 1 to 10, and drafts a first outreach email. A person reviews every draft in a web dashboard (approve, reject, edit, add a note) before anything would be sent. **The project never sends emails. It stops at drafts.**

Built for the BSCOOL outreach brief, but the brand, country and target customer type all live in one settings file, so it can be pointed at a different brand or market without touching the code.

## Stack
- **Frontend:** Next.js, React, TypeScript, Tailwind CSS (review dashboard)
- **Backend:** Python, FastAPI, Pydantic (agent and REST API)
- **LLM:** Google Gemini API, free tier (picking companies, scoring, drafting)
- **Web search:** Tavily Search API, free tier
- **Storage:** plain JSON files, no database

## How it works
1. **Settings.** `settings.json` holds the brand description, email style, sender, target country, customer type and search queries. Changing it retargets the agent with no code changes.
2. **Discovery.** The agent runs several web searches built from the settings, and Gemini picks 10 to 15 real companies that appear in the results.
3. **Lookup.** Each company is searched again by name plus country. The code picks the company's own homepage by matching its name to the result domains, so websites are never taken from the model's guesses. If no site can be confirmed, the lead is marked "Website not found" and its score is capped at 5.
4. **Scoring and drafting.** Gemini scores each company from 1 to 10 with a short reason and writes a first email in the configured style. Pydantic validates the output against a strict schema, so malformed responses cannot crash the app. Leads the model judges to be the wrong kind of business are dropped.
5. **Human review.** The dashboard has Pending, Approved, Edited and Rejected tabs, inline subject and body editing, and a reviewer note. An approved lead counts as **Edited** when its email was changed.
6. **Learning.** Decisions are saved to `data/decisions.json`. On the next run the agent reads past approvals, rejections, edits and notes, adapts, and skips companies you already reviewed.

## Safety
- There is no email sending code anywhere in the project.
- The dashboard shows a "Draft mode only" banner.
- API keys live in `backend/.env`, which is git-ignored.

## Setup

### 1. Get two free API keys
- **Gemini:** create a key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
- **Tavily:** create a key at [tavily.com](https://www.tavily.com)

### 2. Backend
```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # then add your keys
uvicorn main:app --reload
```
`backend/.env`:
```
GEMINI_API_KEY=your_gemini_key
TAVILY_API_KEY=your_tavily_key
```

### 3. Frontend (new terminal)
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:3000 and click **Run agent**. A run takes roughly 30 to 60 seconds.

To try the dashboard with sample data and no API keys, set `"mock_mode": true` in `settings.json`.

## Settings
| Field | Purpose |
|---|---|
| `mock_mode` | Use sample data instead of calling any API |
| `model` | Gemini model name |
| `brand` | Name, website, description, email style, sender name and role |
| `target` | Country, customer type, minimum and maximum number of leads |
| `search_queries` | Discovery searches. `{country}` is filled in from `target` |
| `files` | Where leads and decisions are saved |

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/settings` | Display fields from settings |
| GET | `/api/leads` | Leads with review status |
| POST | `/api/run` | Run the agent |
| PUT | `/api/decisions` | Save approve or reject, edits and note |
| DELETE | `/api/decisions` | Clear all reviews (leads stay) |

Sample output formats are in `examples/`.

## Known limitations
- **Search can match the wrong business.** Websites are chosen by matching a company's name to a domain, so a similarly named business can be picked. Always open the link and check the company before approving.
- **Some sites are not found.** If the search results do not contain a company's own site, the lead shows "Website not found" and needs a manual check.
- **Free tier quotas.** Each run uses roughly 25 to 30 Tavily credits and a few Gemini requests, so avoid unnecessary reruns. Gemini free tier models and limits change over time, so if a model name is rejected, update `model` in `settings.json`.
- **Gemini Google Search grounding is not used.** It had no quota on the free tier, which is why Tavily handles the search.
- **Facts come from search snippets.** Descriptions of each company are only as good as the search results, so review the emails before using them.

## How this was built
This project was built with AI assistance, which the brief encourages. I used three tools for different jobs:
- **Gemini:** helped me decide the tech stack (Next.js, FastAPI, Pydantic, JSON file storage). The Gemini API also powers the agent itself.
- **Claude:** my main coding partner for designing and writing the agent, the API and the dashboard, and for working through problems such as API quota limits and search results.
- **GitHub Copilot (VS Code):** used mostly for debugging errors as I ran the code.

My role was directing the work and checking the results:
- I tested every iteration and compared the output against BSCOOL's real website, catching problems such as invented product claims, wrong or missing company websites, and stale cards in the dashboard.
- I made the decisions when I hit limits. Gemini search had no free quota, so I added Tavily for search, and I kept a human review step because search can match the wrong business.
- I reviewed the leads and emails by hand and tested the approve, reject, edit and rerun loop myself.