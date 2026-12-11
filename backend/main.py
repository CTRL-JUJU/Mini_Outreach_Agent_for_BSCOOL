import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import agent
from models import DecisionIn, Decision

app = FastAPI(title="Outreach Agent API (draft mode only, never sends email)")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])


def view(s):
    decisions = {d.company: d for d in agent.load_decisions(s)}
    out = []
    for l in agent.load_leads(s):
        d = decisions.get(l.company)
        status = "pending" if not d else "rejected" if d.status == "rejected" else "edited" if d.edited else "approved"
        out.append({"lead": l.model_dump(), "status": status, "decision": d.model_dump() if d else None})
    return out


@app.get("/api/settings")
def get_settings():
    s = agent.load_settings()  # only non-secret display fields
    return {"brand": s["brand"]["name"], "tagline": s["brand"].get("tagline", ""), "country": s["target"]["country"],
            "customer_type": s["target"]["customer_type"], "mock_mode": s.get("mock_mode", False)}


@app.get("/api/leads")
def get_leads():
    return view(agent.load_settings())


@app.post("/api/run")
def run():
    s = agent.load_settings()
    try:
        agent.run_agent(s)
    except Exception as e:
        raise HTTPException(500, str(e))
    return view(s)


@app.put("/api/decisions")
def save_decision(d: DecisionIn):
    s = agent.load_settings()
    lead = next((l for l in agent.load_leads(s) if l.company == d.company), None)
    if not lead:
        raise HTTPException(404, "Unknown company")
    edited = d.email_subject != lead.email_subject or d.email_body != lead.email_body
    decisions = {x.company: x for x in agent.load_decisions(s)}
    decisions[d.company] = Decision(**d.model_dump(), edited=edited)
    agent.path(s, "decisions").write_text(
        json.dumps([x.model_dump() for x in decisions.values()], indent=2, ensure_ascii=False), "utf-8")
    return view(s)


@app.delete("/api/decisions")
def reset_decisions():
    """Clear every approval, rejection, edit and note. The leads stay."""
    s = agent.load_settings()
    p = agent.path(s, "decisions")
    if p.exists():
        p.unlink()
    return view(s)