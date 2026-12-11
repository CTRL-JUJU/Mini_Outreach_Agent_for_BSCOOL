"use client";

import { useCallback, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Lead = {
  company: string; website: string; location: string; score: number;
  score_reason: string; email_subject: string; email_body: string;
};
type Status = "pending" | "approved" | "edited" | "rejected";
type Item = { lead: Lead; status: Status; decision: { note: string; email_subject: string; email_body: string } | null };
type Info = { brand: string; country: string; customer_type: string; mock_mode: boolean };

const TABS: { key: Status | "all"; label: string }[] = [
  { key: "pending", label: "Pending" }, { key: "approved", label: "Approved" },
  { key: "edited", label: "Edited" }, { key: "rejected", label: "Rejected" }, { key: "all", label: "All" },
];
const BADGE: Record<Status, string> = {
  pending: "bg-zinc-100 text-zinc-700", approved: "bg-emerald-100 text-emerald-800",
  edited: "bg-amber-100 text-amber-800", rejected: "bg-rose-100 text-rose-800",
};

async function call(path: string, init?: RequestInit) {
  const res = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json" } });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail ?? `Request failed (${res.status})`);
  return res.json();
}

function Card({ item, onSave }: { item: Item; onSave: (d: object) => Promise<void> }) {
  const { lead, decision } = item;
  const [subject, setSubject] = useState(decision?.email_subject ?? lead.email_subject);
  const [body, setBody] = useState(decision?.email_body ?? lead.email_body);
  const [note, setNote] = useState(decision?.note ?? "");
  const [busy, setBusy] = useState(false);
  const changed = subject !== (decision?.email_subject ?? lead.email_subject) ||
  body !== (decision?.email_body ?? lead.email_body);

  const save = async (status: "approved" | "rejected") => {
    setBusy(true);
    await onSave({ company: lead.company, status, email_subject: subject, email_body: body, note });
    setBusy(false);
  };

  return (
    <article className="rounded-xl border border-zinc-200 bg-white p-5 shadow-sm">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900">{lead.company}</h2>
          {lead.website.startsWith("http") ? (
            <a href={lead.website} target="_blank" rel="noreferrer" className="text-sm text-blue-600 hover:underline">
              {lead.website}
            </a>
          ) : (
            <span className="text-sm text-zinc-400">Website not found</span>
          )}
          <p className="text-sm text-zinc-500">{lead.location}</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <span className="rounded-full bg-zinc-900 px-3 py-1 text-sm font-semibold text-white">{lead.score}/10</span>
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${BADGE[item.status]}`}>
            {item.status}
          </span>
        </div>
      </header>
      <p className="mt-3 text-sm text-zinc-700"><span className="font-medium">Why this score: </span>{lead.score_reason}</p>
      <div className="mt-4 space-y-3">
        <input value={subject} onChange={(e) => setSubject(e.target.value)} aria-label="Email subject"
          className="w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm font-medium text-zinc-900" />
        <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={9} aria-label="Email body"
          className="w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm text-zinc-900" />
        <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Reviewer note (optional)"
          aria-label="Reviewer note" className="w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm text-zinc-900" />
      </div>
      <footer className="mt-4 flex items-center gap-3">
        <button disabled={busy} onClick={() => save("approved")}
          className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50">
          {changed ? "Approve with edits" : "Approve"}
        </button>
        <button disabled={busy} onClick={() => save("rejected")}
          className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700 disabled:opacity-50">
          Reject
        </button>
        {changed && <span className="text-xs text-amber-700">Unsaved edits to the email</span>}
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
      setError("Cannot reach the backend. Start it with: uvicorn main:app --reload (inside /backend).");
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

  const count = (k: Status | "all") => (k === "all" ? items.length : items.filter((i) => i.status === k).length);
  const shown = items.filter((i) => tab === "all" || i.status === tab);

  return (
    <main className="mx-auto min-h-screen max-w-3xl px-4 py-8 text-zinc-900">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">{info?.brand ?? "Outreach"} outreach review</h1>
          <p className="text-sm text-zinc-500">
            {info ? `${info.country} · ${info.customer_type}` : "Loading settings..."}
          </p>
        </div>
        <button onClick={run} disabled={running}
          className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:opacity-50">
          {running ? "Agent is working..." : "Run agent"}
        </button>
      </header>

      <div className="mb-5 rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm text-emerald-900">
        <strong>Draft mode only.</strong> This tool never sends real emails.
        {info?.mock_mode && <span className="ml-2 rounded bg-amber-200 px-2 py-0.5 text-xs">Mock data</span>}
      </div>

      {error && <div role="alert" className="mb-4 rounded-lg bg-rose-50 px-4 py-2 text-sm text-rose-800">{error}</div>}

      <nav className="mb-5 flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button key={t.key} onClick={() => setTab(t.key)}
            className={`rounded-full px-4 py-1.5 text-sm font-medium ${tab === t.key ? "bg-zinc-900 text-white" : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"}`}>
            {t.label} ({count(t.key)})
          </button>
        ))}
      </nav>

      <section className="space-y-5">
        {shown.length === 0 && (
          <p className="rounded-lg border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500">
            {items.length === 0 ? "No leads yet. Click Run agent." : "Nothing in this tab."}
          </p>
        )}
        {shown.map((i) => (
          <Card key={`${i.lead.company}|${i.status}|${i.lead.email_subject}|${i.lead.email_body}`} item={i} onSave={save} />
        ))}
      </section>
    </main>
  );
}
