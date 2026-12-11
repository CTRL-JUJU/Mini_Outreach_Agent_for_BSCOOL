"""Outreach agent. Finds companies, scores them, drafts first emails.
It has no email sending code. It stops at leads.json for a human to review."""
import json, os, httpx, time, re
from pathlib import Path
from dotenv import load_dotenv
from models import Lead, LeadList, Decision, CandidateList
from urllib.parse import urlparse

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


def tavily_search(queries: list[str], per_query: int = 5) -> str:
    key = os.environ.get("TAVILY_API_KEY")
    if not key:
        raise RuntimeError("TAVILY_API_KEY is not set (see backend/.env.example).")
    seen, blocks = set(), []
    for q in queries:
        r = httpx.post("https://api.tavily.com/search",
                       headers={"Authorization": f"Bearer {key}"},
                       json={"query": q, "search_depth": "basic", "max_results": per_query},
                       timeout=30)
        r.raise_for_status()
        for item in r.json().get("results", []):
            if item["url"] in seen:
                continue
            seen.add(item["url"])
            blocks.append(f"Title: {item['title']}\nURL: {item['url']}\nSnippet: {item['content'][:600]}")
    return "\n\n".join(blocks)


def gen(client, **kwargs):
    """Call Gemini, retrying a few times when Google is briefly overloaded or rate limiting."""
    from google.genai import errors
    for attempt in range(4):
        try:
            return client.models.generate_content(**kwargs)
        except errors.APIError as e:
            if e.code in (429, 500, 503) and attempt < 3:
                time.sleep(3 * 2 ** attempt)  # waits 3s, 6s, then 12s
                continue
            raise


GENERIC = {"the", "and", "pty", "ltd", "australia", "australian", "store", "stores", "shop", "shops",
           "online", "boutique", "toy", "toys", "kids", "kid", "children", "childrens", "art", "craft",
           "crafts", "hobbies", "gifts", "gift", "distributors", "more", "than", "just"}
BLOCKED = ("facebook.", "instagram.", "linkedin.", "amazon.", "ebay.", "wikipedia.", "yelp.", "tiktok.",
           "pinterest.", "youtube.", "twitter.", "x.com", "reddit.", "gumtree.", "truelocal.",
           "yellowpages.", "google.", "tripadvisor.", "jooble.", "indeed.", "glassdoor.", "bing.",
           "wordpress.com", "blogspot.")


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("&", "and"))


def pick_site(company: str, results: str) -> str:
    """Pick the company's own homepage from its search results by matching its name to the domain."""
    tokens = [t for t in re.findall(r"[a-z0-9]+", company.lower().replace("&", " and ")) if len(t) > 2]
    key = [t for t in tokens if t not in GENERIC] or tokens
    best, best_score = "", 0
    for url in re.findall(r"URL: (\S+)", results):
        p = urlparse(url)
        netloc = p.netloc.lower()
        if not netloc or any(b in netloc + "." for b in BLOCKED):
            continue
        label = re.sub(r"[^a-z0-9]", "", netloc.removeprefix("www.").split(".")[0])
        if key and key[0] not in label:  # the first distinctive word of the name must be in the domain
            continue
        score = sum(len(t) for t in key if t in label)
        if label and label in norm(company):
            score = max(score, len(label))
        if score > best_score:
            best, best_score = f"{p.scheme}://{p.netloc}", score
    return best if best_score >= 4 else ""


def run_agent(s: dict) -> list[Lead]:
    evidence = ""  # all search text seen, used to check that websites are real
    results_by_key = {}
    decided = {norm(d.company) for d in load_decisions(s)}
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
        brand_line = f"Brand: {b['name']} ({b['website']}). About: {b['about']}"

        def json_cfg(schema):
            return types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema)

        # Step 1: discovery search, then pick candidate companies from the results
        queries = [q.format(country=t["country"]) for q in s["search_queries"]]
        discovery = tavily_search(queries, per_query=8)
        found = gen(client,
            model=s["model"],
            contents=(f"Web search results:\n{discovery}\n\n{brand_line}\n{hint}\n"
                      f"List {t['count_max'] + len(decided)} distinct real companies in {t['country']} that are "
                      f"{t['customer_type']}, and never fewer than {t['count_min']}. The results may be "
                      "articles or directories, so pull out every actual shop and company they mention, "
                      "including smaller local shops. Only include companies that appear in the results. "
                      "For each give company (exact name), location, what_they_sell and why_fit."),
            config=json_cfg(CandidateList),
        )
        candidates = (found.parsed or CandidateList.model_validate_json(found.text)).candidates
        candidates = [c for c in candidates if norm(c.company) not in decided]  # skip reviewed ones before searching

        # Step 2: look up each company by name plus country to find its own website
        blocks, failures = [], 0
        for c in candidates:
            try:
                res = tavily_search([f"{c.company} {t['country']}"], per_query=5)
            except Exception as e:
                res, failures = "", failures + 1
                print(f"Search failed for {c.company}: {e}")
            evidence += res
            results_by_key[norm(c.company)] = res
            blocks.append(f"COMPANY: {c.company}\nLocation: {c.location}\nSells: {c.what_they_sell}\n"
                          f"Why it fits: {c.why_fit}\nSearch results for this company:\n{res or 'none'}")
        if candidates and failures == len(candidates):
            raise RuntimeError("Every company lookup failed. Check TAVILY_API_KEY and your Tavily usage.")

        # Step 3: score and draft, validated by Pydantic
        resp = gen(client,
            model=s["model"],
            contents=("\n\n".join(blocks) + f"\n\n{brand_line}\n"
                      "Return one entry for EVERY company above, none left out. For each return company "
                      "(exact name), website, location, score, score_reason, email_subject and email_body.\n"
                      "website: copy exactly one URL from that company's own search results that is the "
                      "company's own website or online shop. Never use marketplaces, social media, "
                      "directories, review sites or news. If none fits, write unknown.\n"
                      "score: 1 to 10 for fit with the brand, size and reach, and likelihood of replying. "
                      "Use the full range: 9 to 10 only for clearly ideal fits, 5 to 7 for partial fits, "
                      "and give at most two companies 9 or above.\n"
                      "If the search results show the company is a different kind of business, or you "
                      "cannot find it at all, score it 1.\n"
                      "score_reason: one internal sentence about the company, in the third person. It is "
                      "never shown to the company.\n"
                      "email_body: write it directly to the company using 'you' and 'your', never 'they' or "
                      "'their'. Never copy or paraphrase score_reason into it. Mention BSCOOL in one or two "
                      "sentences naming only the products relevant to this shop. Do not paste the whole "
                      f"brand description. Style: {b['email_style']}\n"
                      f"Sign off as {b['sender_name']}, {b['sender_role']}. Use only facts from the search "
                      f"results and the brand description. Do not invent facts about the company.{hint}"),
            config=json_cfg(LeadList),
        )
        leads = (resp.parsed or LeadList.model_validate_json(resp.text)).leads
        print(f"candidates={len(candidates)} leads={len(leads)} lookup_failures={failures}")
        
    kept = [l for l in load_leads(s) if norm(l.company) in decided]  # reviewed leads stay on the dashboard
    leads = [l for l in leads if norm(l.company) not in decided]     # never re-draft a reviewed company

    # Drop leads the model judged not to be a real fit, then pick websites in code, not from the model
    leads = [l for l in leads if l.score > 3]
    for l in leads:
        l.email_body = re.sub(r"\b(BSCOOL) \1\b", r"\1", l.email_body)  # fixes 'BSCOOL BSCOOL Mini'
        if not s.get("mock_mode"):
            pool = results_by_key.get(norm(l.company), "") + "\n" + evidence + "\n" + discovery
            site = pick_site(l.company, pool)
            if not site:  # second chance: search specifically for the official site
                try:
                    extra = tavily_search([f"{l.company} official website {t['country']}"], per_query=5)
                    site = pick_site(l.company, extra)
                except Exception as e:
                    print(f"Second search failed for {l.company}: {e}")
            l.website = site or "unknown"
        if not l.website.startswith("http"):
            l.website = "unknown"
            l.score = min(l.score, 5)
            l.score_reason += " Website not confirmed, verify before outreach."

    leads.sort(key=lambda l: l.score, reverse=True)
    leads += kept
    path(s, "leads").write_text(json.dumps([l.model_dump() for l in leads], indent=2, ensure_ascii=False), "utf-8")
    return leads