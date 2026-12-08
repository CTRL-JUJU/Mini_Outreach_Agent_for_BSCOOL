"""Mini Outreach Agent. Finds companies, scores them, drafts first emails.
It NEVER sends email. It stops at drafts.json for a human to review.
Run:  python agent.py
"""
import json, os, re, sys

SETTINGS_FILE = "settings.json"


def load_settings():
    with open(SETTINGS_FILE, encoding="utf-8") as f:
        return json.load(f)


def load_decisions(s):
    """Past human decisions, fed back to the agent so it can learn."""
    path = s["files"]["decisions"]
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def learning_hint(decisions):
    if not decisions:
        return ""
    lines = []
    for d in decisions[-20:]:
        line = f"- {d['company']}: {d['status']}"
        if d.get("note"):
            line += f" (note: {d['note']})"
        if d.get("edited"):
            line += " (human edited the email)"
        lines.append(line)
    return ("\nPast human feedback. Prefer companies like the approved ones, "
            "avoid ones like the rejected ones, and respect the notes:\n" + "\n".join(lines))


def mock_drafts(s):
    brand = s["brand"]["name"]
    sample = [
        ("Example Toys Pty Ltd", "https://example.com.au", 8,
         "Sample company. Stocks children's toys and has an online store."),
        ("Sample Books Australia", "https://example.org.au", 6,
         "Sample company. Independent children's bookshop chain."),
    ]
    out = []
    for name, site, score, why in sample:
        out.append({
            "company": name, "website": site, "score": score, "reason": why,
            "subject": f"Introducing {brand} to {name}",
            "email": f"Hi {name} team,\n\n(Sample email) We would love to tell you about {brand}.\n\nBest,\n{s['brand']['sender_name']}",
        })
    return out


def find_companies(client, types, s, hint):
    t, b = s["target"], s["brand"]
    prompt = (
        f"Use Google Search to find {t['count_min']} to {t['count_max']} real companies in "
        f"{t['country']} that are {t['customer_type']}.\n"
        f"Brand to sell: {b['name']} ({b['website']}). About it: {b['about']}\n{hint}\n"
        "For each company give: name, website, what they sell, why they could sell this brand. "
        "Only include companies you actually found. One company per paragraph."
    )
    resp = client.models.generate_content(
        model=s["model"], contents=prompt,
        config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]),
    )
    return resp.text


def score_and_write(client, types, s, research):
    t, b = s["target"], s["brand"]
    prompt = (
        f"Research notes about possible {t['country']} sellers for {b['name']}:\n{research}\n\n"
        f"Brand: {b['name']} ({b['website']}). About: {b['about']}\n"
        f"For each company return JSON with keys: company, website, score (integer 1 to 10), "
        f"reason (1 to 2 sentences on why that score), subject, email.\n"
        f"Score by fit with the brand, size and reach, and likelihood of replying.\n"
        f"Write each email as a first outreach in this style: {b['email_style']}.\n"
        f"Sign off as {b['sender_name']}, {b['sender_role']}. Do not invent facts about the company. "
        f"Return a JSON array only."
    )
    resp = client.models.generate_content(
        model=s["model"], contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(re.sub(r"^```json|```$", "", resp.text.strip()))


def main():
    s = load_settings()
    if s.get("mock_mode"):
        drafts = mock_drafts(s)
    else:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            sys.exit("Set GEMINI_API_KEY first, or set mock_mode to true in settings.json")
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=key)
        hint = learning_hint(load_decisions(s))
        print("Searching for companies...")
        research = find_companies(client, types, s, hint)
        print("Scoring and writing emails...")
        drafts = score_and_write(client, types, s, research)
    drafts.sort(key=lambda d: d["score"], reverse=True)
    with open(s["files"]["drafts"], "w", encoding="utf-8") as f:
        json.dump(drafts, f, indent=2, ensure_ascii=False)
    print(f"Done. {len(drafts)} drafts saved to {s['files']['drafts']}. Nothing was sent.")
    print("Review them with:  streamlit run app.py")


if __name__ == "__main__":
    main()
