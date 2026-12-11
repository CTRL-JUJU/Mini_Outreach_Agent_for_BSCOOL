"use client";

import { useCallback, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Lead = {
  company: string; website: string; location: string; score: number;
  score_reason: string; email_subject: string; email_body: string;
};
type Status = "pending" | "approved" | "edited" | "rejected";
type Item = { lead: Lead; status: Status; decision: { note: string; email_subject: string; email_body: string } | null };
type Info = { brand: string; tagline: string; country: string; customer_type: string; mock_mode: boolean };

const TABS: { key: Status | "all"; label: string }[] = [
  { key: "pending", label: "Pending" }, { key: "approved", label: "Approved" },
  { key: "edited", label: "Edited" }, { key: "rejected", label: "Rejected" }, { key: "all", label: "All" },
];

const STATUS: Record<Status, { label: string; badge: string; accent: string }> = {
  pending: { label: "Pending", badge: "bg-bs-lilac-deep text-bs-plum", accent: "border-t-bs-plum-soft" },
  approved: { label: "Approved", badge: "bg-bs-teal-tint text-bs-teal-dark", accent: "border-t-bs-teal" },
  edited: { label: "Edited", badge: "bg-bs-sun-tint text-bs-sun-text", accent: "border-t-bs-sun" },
  rejected: { label: "Rejected", badge: "bg-bs-pink-tint text-bs-pink-dark", accent: "border-t-bs-pink" },
};

const TAG_COLORS = ["text-bs-sky", "text-bs-pink", "text-bs-sun"];

const scoreStyle = (n: number) =>
  n >= 8 ? "bg-bs-teal-dark text-white" : n >= 6 ? "bg-bs-sun text-bs-ink" : "bg-bs-pink-dark text-white";

async function call(path: string, init?: RequestInit) {
  const res = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json" } });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail ?? `Request failed (${res.status})`);
  return res.json();
}

const field =
  "w-full rounded-xl border border-bs-line bg-white px-3 py-2 text-sm text-bs-ink outline-none " +
  "placeholder:text-bs-plum/50 focus:border-bs-plum-soft focus:ring-2 focus:ring-bs-plum-soft/30";

function Card({ item, onSave }: { item: Item; onSave: (d: object) => Promise<void> }) {
  const { lead, decision } = item;
  const [subject, setSubject] = useState(decision?.email_subject ?? lead.email_subject);
  const [body, setBody] = useState(decision?.email_body ?? lead.email_body);
  const [note, setNote] = useState(decision?.note ?? "");
  const [busy, setBusy] = useState(false);
  const changed =
    subject !== (decision?.email_subject ?? lead.email_subject) ||
    body !== (decision?.email_body ?? lead.email_body);
  const hasSite = lead.website.startsWith("http");
  const st = STATUS[item.status];

  const save = async (status: "approved" | "rejected") => {
    setBusy(true);
    await onSave({ company: lead.company, status, email_subject: subject, email_body: body, note });
    setBusy(false);
  };

  return (
    <article className={`rounded-3xl border border-bs-line border-t-4 bg-white p-5 shadow-sm sm:p-6 ${st.accent}`}>
      <header className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h2 className="font-display text-2xl leading-tight text-bs-plum">{lead.company}</h2>
          {hasSite ? (
            <a href={lead.website} target="_blank" rel="noreferrer"
              className="break-all text-sm font-medium text-bs-teal-dark underline-offset-2 hover:underline">
              {lead.website}
            </a>
          ) : (
            <span className="inline-block rounded-full bg-bs-pink-tint px-2.5 py-0.5 text-xs font-medium text-bs-pink-dark">
              Website not found
            </span>
          )}
          <p className="mt-0.5 text-sm text-bs-plum/70">{lead.location}</p>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-2">
          <span title="Fit score out of 10"
            className={`flex h-12 w-12 items-center justify-center rounded-full text-lg font-bold ${scoreStyle(lead.score)}`}>
            {lead.score}
          </span>
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${st.badge}`}>{st.label}</span>
        </div>
      </header>

      <p className="mt-3 rounded-xl bg-bs-lilac px-3 py-2 text-sm leading-relaxed text-bs-ink">
        <span className="font-semibold text-bs-plum">Why this score: </span>{lead.score_reason}
      </p>

      <div className="mt-4 space-y-3">
        <input value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Email subject"
          className={`${field} font-semibold`} />
        <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={10} aria-label="Email body"
          className={`${field} leading-relaxed`} />
        <input value={note} onChange={(e) => setNote(e.target.value)} aria-label="Reviewer note"
          placeholder="Reviewer note, for example: prefer shops that focus on children" className={field} />
      </div>

      <footer className="mt-4 flex flex-wrap items-center gap-3">
        <button disabled={busy} onClick={() => save("approved")}
          className="rounded-full bg-bs-teal-dark px-5 py-2 text-sm font-bold text-white transition hover:bg-bs-teal focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-bs-plum disabled:opacity-50">
          {changed ? "Approve with edits" : "Approve"}
        </button>
        <button disabled={busy} onClick={() => save("rejected")}
          className="rounded-full border-2 border-bs-pink-dark bg-white px-5 py-2 text-sm font-bold text-bs-pink-dark transition hover:bg-bs-pink-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-bs-plum disabled:opacity-50">
          Reject
        </button>
        {changed && <span className="text-xs font-medium text-bs-sun-text">You have unsaved changes to this email</span>}
      </footer>
    </article>
  );
}

export default function Home() {
  const [info, setInfo] = useState<Info | null>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [tab, setTab] = useState<Status | "all">("pending");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setInfo(await call("/api/settings"));
      setItems(await call("/api/leads"));
      setError("");
    } catch {
      setError("Cannot reach the backend. Start it with: uvicorn main:app --reload (inside the backend folder).");
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const run = async () => {
    setRunning(true); setError("");
    try { setItems(await call("/api/run", { method: "POST" })); setTab("pending"); }
    catch (e) { setError((e as Error).message); }
    setRunning(false);
  };
  const save = async (d: object) => {
    try { setItems(await call("/api/decisions", { method: "PUT", body: JSON.stringify(d) })); }
    catch (e) { setError((e as Error).message); }
  };
  const reset = async () => {
    if (!window.confirm("Clear every approval, rejection, edit and note? The leads stay.")) return;
    try { setItems(await call("/api/decisions", { method: "DELETE" })); setTab("pending"); }
    catch (e) { setError((e as Error).message); }
  };

  const count = (k: Status | "all") => (k === "all" ? items.length : items.filter((i) => i.status === k).length);
  const reviewed = items.filter((i) => i.status !== "pending").length;
  const pct = items.length ? Math.round((reviewed / items.length) * 100) : 0;
  const shown = items.filter((i) => tab === "all" || i.status === tab);
  const tagline = (info?.tagline ?? "").split(/(?<=\.)\s+/).filter(Boolean);

  return (
    <div className="min-h-screen">
      <header className="bg-gradient-to-br from-bs-plum-deep via-bs-plum to-bs-plum-soft text-white">
        <div className="mx-auto flex max-w-3xl flex-wrap items-start justify-between gap-5 px-4 py-8 sm:py-10">
          <div className="min-w-0">
            <div className="flex items-center gap-3">
              <span aria-hidden className="relative inline-block h-7 w-11 shrink-0">
                <span className="absolute left-0 top-0 h-7 w-7 rounded-full bg-bs-teal opacity-90" />
                <span className="absolute left-4 top-0 h-7 w-7 rounded-full bg-bs-pink opacity-90" />
              </span>
              <h1 className="font-display text-3xl leading-tight sm:text-4xl">
                {info ? `${info.brand} ` : ""}Mini Outreach Agent Review
              </h1>
            </div>
            {tagline.length > 0 && (
              <p className="mt-2 font-display text-xl">
                {tagline.map((part, i) => (
                  <span key={part} className={`mr-3 ${TAG_COLORS[i % TAG_COLORS.length]}`}>{part}</span>
                ))}
              </p>
            )}
            {info && (
              <p className="mt-3 max-w-xl text-sm leading-relaxed text-white/80">
                <span className="font-semibold text-white">Target market: {info.country}.</span>{" "}
                Looking for {info.customer_type}.
              </p>
            )}
          </div>
          <button onClick={run} disabled={running}
            className="rounded-full bg-bs-sun px-6 py-2.5 text-sm font-bold text-bs-ink shadow-lg transition hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white disabled:opacity-60">
            {running ? "Agent is working..." : "Run agent"}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-6">
        <div className="mb-5 flex flex-wrap items-center gap-2 rounded-2xl border border-bs-sky bg-bs-sky-tint px-4 py-2.5 text-sm text-bs-plum-deep">
          <svg aria-hidden viewBox="0 0 20 20" className="h-5 w-5 shrink-0 fill-bs-teal-dark">
            <path d="M10 1.5 3 4.2v5.1c0 4.2 2.9 7.6 7 9.2 4.1-1.6 7-5 7-9.2V4.2l-7-2.7Zm-1.2 11.6-2.6-2.6 1.1-1.1 1.5 1.5 3.6-3.6 1.1 1.1-4.7 4.7Z" />
          </svg>
          <span><strong>Draft mode only.</strong> This tool never sends real emails.</span>
          {info?.mock_mode && (
            <span className="rounded-full bg-bs-sun px-2.5 py-0.5 text-xs font-semibold text-bs-ink">Mock data</span>
          )}
        </div>

        {error && (
          <div role="alert" className="mb-5 rounded-2xl border border-bs-pink bg-bs-pink-tint px-4 py-3 text-sm font-medium text-bs-pink-dark">
            {error}
          </div>
        )}

        <section className="mb-5 rounded-3xl border border-bs-line bg-white px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm font-semibold text-bs-plum">
              {reviewed} of {items.length} reviewed
            </p>
            <button onClick={reset} disabled={reviewed === 0}
              className="rounded-full px-3 py-1 text-xs font-semibold text-bs-plum underline-offset-2 hover:bg-bs-lilac-deep hover:underline focus-visible:outline-2 focus-visible:outline-bs-plum disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:no-underline">
              Reset reviews
            </button>
          </div>
          <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-bs-lilac-deep"
            role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Review progress">
            <div className="h-full rounded-full bg-gradient-to-r from-bs-teal to-bs-pink transition-all duration-500" style={{ width: `${pct}%` }} />
          </div>
        </section>

        <nav className="mb-5 flex flex-wrap gap-2" aria-label="Filter leads by status">
          {TABS.map((t) => (
            <button key={t.key} onClick={() => setTab(t.key)} aria-pressed={tab === t.key}
              className={`rounded-full px-4 py-1.5 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-bs-plum ${
                tab === t.key ? "bg-bs-plum text-white" : "border border-bs-line bg-white text-bs-plum hover:bg-bs-lilac-deep"
              }`}>
              {t.label} ({count(t.key)})
            </button>
          ))}
        </nav>

        {running && (
          <div role="status" className="mb-5 flex items-center gap-3 rounded-3xl border border-bs-line bg-white px-5 py-4 text-sm text-bs-plum">
            <span aria-hidden className="h-5 w-5 shrink-0 animate-spin rounded-full border-2 border-bs-lilac-deep border-t-bs-pink" />
            The agent is searching the web and drafting emails. This usually takes about a minute.
          </div>
        )}

        <section className="space-y-5">
          {shown.length === 0 && !running && (
            <p className="rounded-3xl border-2 border-dashed border-bs-line bg-white/60 px-6 py-10 text-center text-sm text-bs-plum">
              {items.length === 0
                ? "No leads yet. Click Run agent to find companies and draft emails."
                : `Nothing in ${TABS.find((t) => t.key === tab)?.label} yet.`}
            </p>
          )}
          {shown.map((i) => (
            <Card key={`${i.lead.company}|${i.status}|${i.lead.email_subject}|${i.lead.email_body}`} item={i} onSave={save} />
          ))}
        </section>
      </main>
    </div>
  );
}