"""Outreach agent. Finds companies, scores them, drafts first emails.
It has no email sending code. It stops at leads.json for a human to review."""
import json, os
from pathlib import Path
from dotenv import load_dotenv
from models import Lead, LeadList, Decision

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(Path(__file__).resolve().parent / ".env")


def load_settings() -> dict:
    return json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))


def path(s: dict, key: str) -> Path:
    p = ROOT / s["files"][key]
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def load_decisions(s: dict) -> list[Decision]:
    p = path(s, "decisions")
    return [Decision(**d) for d in json.loads(p.read_text("utf-8"))] if p.exists() else []


def load_leads(s: dict) -> list[Lead]:
    p = path(s, "leads")
    return [Lead(**d) for d in json.loads(p.read_text("utf-8"))] if p.exists() else []


def feedback_block(decisions: list[Decision]) -> str:
    """Past human choices, fed into the prompt so the agent adapts."""
    if not decisions:
        return ""
    lines = []
    for d in decisions[-25:]:
        extra = " (human rewrote the email, so match their wording and tone)" if d.edited else ""
        note = f" Note: {d.note}" if d.note else ""
        lines.append(f"- {d.company}: {d.status}.{extra}{note}")
    return ("\nPast human feedback. Prefer companies similar to approved ones, avoid ones "
            "similar to rejected ones, and obey the notes. Do not repeat these companies:\n"
            + "\n".join(lines))


def mock_leads(s: dict) -> list[Lead]:
    b = s["brand"]
    names = [("Example Toys Pty Ltd", 8), ("Sample Books Australia", 6), ("Demo Kids Distribution", 4)]
    return [Lead(company=n, website="https://example.com.au", location=s["target"]["country"], score=sc,
                 score_reason="Sample data for testing the review screen.",
                 email_subject=f"Introducing {b['name']} to {n}",
                 email_body=f"Hi {n} team,\n\n(Sample email) We would love to tell you about {b['name']}.\n\nBest,\n{b['sender_name']}")
            for n, sc in names]


def run_agent(s: dict) -> list[Lead]:
    if s.get("mock_mode"):
        leads = mock_leads(s)
    else:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set (see backend/.env.example) or enable mock_mode.")
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=key)
        t, b = s["target"], s["brand"]
        hint = feedback_block(load_decisions(s))

        # Step 1: grounded web search (search cannot be combined with JSON schema output)
        research = client.models.generate_content(
            model=s["model"],
            contents=(f"Use Google Search to find {t['count_min']} to {t['count_max']} real companies in "
                      f"{t['country']} that are {t['customer_type']}.\nBrand: {b['name']} ({b['website']}). "
                      f"About: {b['about']}\n{hint}\nFor each: name, website, city or region, what they sell, "
                      "why they could sell this brand. Only include companies you actually found."),
            config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]),
        ).text

        # Step 2: structured scoring and email drafting, validated by Pydantic
        resp = client.models.generate_content(
            model=s["model"],
            contents=(f"Research notes:\n{research}\n\nBrand: {b['name']} ({b['website']}). About: {b['about']}\n"
                      "For each company give score (1 to 10) for fit with the brand, size and reach, and "
                      "likelihood of replying, with a short score_reason. Write email_subject and email_body "
                      f"as a first outreach email in this style: {b['email_style']}. Sign off as "
                      f"{b['sender_name']}, {b['sender_role']}. Do not invent facts about the company.{hint}"),
            config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=LeadList),
        )
        leads = (resp.parsed or LeadList.model_validate_json(resp.text)).leads

    leads.sort(key=lambda l: l.score, reverse=True)
    path(s, "leads").write_text(json.dumps([l.model_dump() for l in leads], indent=2, ensure_ascii=False), "utf-8")
    return leads
