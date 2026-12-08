"""Review screen. Approve, reject, or edit each draft and add a note.
Run:  streamlit run app.py
"""
import json, os
import streamlit as st

S = json.load(open("settings.json", encoding="utf-8"))
DRAFTS, DECISIONS = S["files"]["drafts"], S["files"]["decisions"]

st.set_page_config(page_title=f"{S['brand']['name']} Outreach Review", layout="centered")
st.title(f"{S['brand']['name']} outreach review")
st.caption("Drafts only. Nothing is ever sent from here.")

if not os.path.exists(DRAFTS):
    st.warning("No drafts yet. Run `python agent.py` first.")
    st.stop()

drafts = json.load(open(DRAFTS, encoding="utf-8"))
decisions = {d["company"]: d for d in (json.load(open(DECISIONS, encoding="utf-8")) if os.path.exists(DECISIONS) else [])}

done = len(decisions)
st.progress(done / len(drafts) if drafts else 0, text=f"{done} of {len(drafts)} reviewed")

for i, d in enumerate(drafts):
    prev = decisions.get(d["company"])
    badge = {"approved": "✅", "rejected": "❌"}.get(prev["status"], "") if prev else "⏳"
    with st.expander(f"{badge} {d['company']}  |  score {d['score']}/10", expanded=prev is None):
        st.markdown(f"[{d['website']}]({d['website']})")
        st.write(f"**Why this score:** {d['reason']}")
        subject = st.text_input("Subject", prev["subject"] if prev else d["subject"], key=f"s{i}")
        body = st.text_area("Email", prev["email"] if prev else d["email"], height=220, key=f"b{i}")
        note = st.text_input("Note", prev.get("note", "") if prev else "", key=f"n{i}")
        c1, c2, _ = st.columns([1, 1, 3])
        status = "approved" if c1.button("Approve", key=f"a{i}") else "rejected" if c2.button("Reject", key=f"r{i}") else None
        if status:
            decisions[d["company"]] = {
                "company": d["company"], "website": d["website"], "score": d["score"],
                "status": status, "subject": subject, "email": body, "note": note,
                "edited": subject != d["subject"] or body != d["email"],
            }
            json.dump(list(decisions.values()), open(DECISIONS, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
            st.rerun()
