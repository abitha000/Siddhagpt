"use client";

import { useCallback, useEffect, useState } from "react";
import { BookOpen, LockKeyhole, RefreshCw, ShieldCheck, UploadCloud, LogOut, AlertCircle, CheckCircle2 } from "lucide-react";

type Book = { object_key: string; file_name: string; size_bytes: number; last_modified?: string | null };
type ImportResult = { title: string; page_count: number; pages_saved: number; pages_with_selectable_text: number; pages_requiring_ocr: number; source_id: string };
type ImportProgress = { title: string; pages_done: number; pages_total: number; status: string };

function formatSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function AdminPage() {
  const [password, setPassword] = useState("");
  const [authenticated, setAuthenticated] = useState(false);
  const [books, setBooks] = useState<Book[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [results, setResults] = useState<ImportResult[]>([]);
  const [progress, setProgress] = useState<ImportProgress | null>(null);

  const loadBooks = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await fetch("/admin/api/books", { cache: "no-store" });
      const data = await response.json();
      if (response.status === 401) {
        setError(data.error || "Your admin session was not accepted. Please sign in again.");
        setAuthenticated(false);
        return;
      }
      if (!response.ok) throw new Error(data.error || "Could not load B2 files.");
      setBooks(data.objects || []);
    } catch (e) { setError(e instanceof Error ? e.message : "Something went wrong."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { if (authenticated) void loadBooks(); }, [authenticated, loadBooks]);

  async function login(e: React.FormEvent) {
    e.preventDefault(); setError(""); setBusy(true);
    try {
      const response = await fetch("/admin/api/auth", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ password }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Login failed.");
      setAuthenticated(true); setPassword("");
    } catch (e) { setError(e instanceof Error ? e.message : "Login failed."); }
    finally { setBusy(false); }
  }

  async function importSelected() {
    if (!selected.length) return;
    setBusy(true); setError(""); setNotice(""); setResults([]); setProgress(null);
    const completed: ImportResult[] = [];
    try {
      for (const object_key of selected) {
        const startResponse = await fetch("/admin/api/books", {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ object_key, rights_status: "unknown" }),
        });
        const jobResponse = await startResponse.text();
        let parsedJob: Record<string, unknown> = {};
        try {
          parsedJob = jobResponse ? JSON.parse(jobResponse) as Record<string, unknown> : {};
        } catch {
          // Preserve non-JSON proxy/server responses for the admin diagnostic.
        }
        if (!startResponse.ok) {
          const serverMessage = typeof parsedJob.detail === "string" ? parsedJob.detail
            : typeof parsedJob.error === "string" ? parsedJob.error
            : jobResponse.trim().slice(0, 800);
          const statusLabel = `HTTP ${startResponse.status}${startResponse.statusText ? ` ${startResponse.statusText}` : ""}`;
          throw new Error(`Could not import ${object_key}. ${statusLabel}.${serverMessage ? ` Backend response: ${serverMessage}` : " The server returned an empty response."}`);
        }

        // Some API deployments import synchronously and return a source record;
        // newer resumable deployments return a queued job. Support both contracts.
        if (parsedJob.status === "imported" && typeof parsedJob.source_id === "string") {
          completed.push({
            title: typeof parsedJob.title === "string" ? parsedJob.title : object_key,
            page_count: typeof parsedJob.page_count === "number" ? parsedJob.page_count : 0,
            pages_saved: typeof parsedJob.pages_saved === "number" ? parsedJob.pages_saved : 0,
            pages_with_selectable_text: typeof parsedJob.pages_with_selectable_text === "number" ? parsedJob.pages_with_selectable_text : 0,
            pages_requiring_ocr: typeof parsedJob.pages_requiring_ocr === "number" ? parsedJob.pages_requiring_ocr : 0,
            source_id: parsedJob.source_id,
          });
          setResults([...completed]);
          setProgress(null);
          continue;
        }

        if (typeof parsedJob.job_id !== "string") {
          const statusLabel = `HTTP ${startResponse.status}${startResponse.statusText ? ` ${startResponse.statusText}` : ""}`;
          throw new Error(`Import response was successful but did not contain a recognized result for ${object_key}. ${statusLabel}. Backend response: ${jobResponse.trim().slice(0, 800)}`);
        }
        const job = parsedJob as { job_id: string; title?: string; page_count?: number };
        setProgress({ title: job.title || object_key, pages_done: 0, pages_total: job.page_count || 0, status: "queued" });

        let state = "queued";
        while (state !== "completed") {
          const response = await fetch("/admin/api/books", {
            method: "POST", headers: { "content-type": "application/json" },
            body: JSON.stringify({ job_id: job.job_id, action: "process" }),
          });
          const data = await response.json();
          if (!response.ok) throw new Error(data.detail || data.error || `Import failed for ${object_key}`);
          state = data.status;
          setProgress({ title: data.title || job.title || object_key, pages_done: data.pages_done || 0, pages_total: data.pages_total || job.page_count || 0, status: state });
          if (state === "failed") throw new Error(data.error || "The import job failed.");
        }

        const statusResponse = await fetch(`/admin/api/books?job_id=${encodeURIComponent(job.job_id)}`, { cache: "no-store" });
        const statusData = await statusResponse.json();
        if (!statusResponse.ok) throw new Error(statusData.error || "Could not verify completed import.");
        completed.push({
          title: statusData.title || job.title || object_key,
          page_count: statusData.pages_total || job.page_count || 0,
          pages_saved: statusData.pages_done || 0,
          pages_with_selectable_text: statusData.pages_with_selectable_text || 0,
          pages_requiring_ocr: statusData.pages_requiring_ocr || 0,
          source_id: statusData.source_version_id || job.job_id,
        });
        setResults([...completed]);
        setProgress(null);
      }
      setNotice(`Imported ${completed.length} book(s). Original B2 files were not changed.`);
      setSelected([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Import failed.");
    } finally { setBusy(false); }
  }

  async function logout() {
    await fetch("/admin/api/auth", { method: "DELETE" });
    setAuthenticated(false); setBooks([]); setSelected([]);
  }

  const toggle = (key: string) => setSelected(current => current.includes(key) ? current.filter(x => x !== key) : [...current, key]);

  if (!authenticated) return (
    <main className="min-h-screen flex items-center justify-center px-5 py-10" style={{ background: "#101411", color: "#edf3ed" }}>
      <form onSubmit={login} className="w-full max-w-sm rounded-3xl border p-7 shadow-2xl" style={{ background: "#171e19", borderColor: "#2c3a30" }}>
        <div className="mb-7 flex h-12 w-12 items-center justify-center rounded-2xl" style={{ background: "#173e2b", color: "#9fe0b6" }}><LockKeyhole size={22}/></div>
        <p className="text-xs font-semibold uppercase tracking-[.22em]" style={{ color: "#9fe0b6" }}>SiddhaGPT / Private workspace</p>
        <h1 className="mt-2 text-2xl font-semibold">Knowledge admin</h1>
        <p className="mt-2 text-sm leading-6" style={{ color: "#aab8ad" }}>Sign in to inspect existing Backblaze B2 books and import them into your knowledge base.</p>
        <label className="mt-7 block text-sm mb-2" htmlFor="admin-password">Admin password</label>
        <input id="admin-password" type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} className="w-full rounded-xl border px-4 py-3 outline-none focus:ring-2" style={{ background: "#0f1511", borderColor: "#34453a", color: "white" }} placeholder="Enter dashboard password"/>
        {error && <p className="mt-3 text-sm text-red-300">{error}</p>}
        <button disabled={busy || !password} className="mt-5 w-full rounded-xl px-4 py-3 font-semibold disabled:opacity-50" style={{ background: "#a7e0b8", color: "#102116" }}>{busy ? "Signing in…" : "Sign in securely"}</button>
      </form>
    </main>
  );

  return (
    <main className="min-h-screen px-4 py-7 sm:px-8" style={{ background: "#101411", color: "#edf3ed" }}>
      <div className="mx-auto max-w-4xl">
        <header className="flex items-center justify-between gap-3 border-b pb-6" style={{ borderColor: "#2b382f" }}>
          <div><p className="text-xs uppercase tracking-[.22em]" style={{ color: "#9fe0b6" }}>SiddhaGPT / Admin</p><h1 className="mt-1 text-2xl font-semibold">Knowledge library</h1><p className="mt-1 text-sm" style={{ color: "#aab8ad" }}>Import existing PDFs from Backblaze without re-uploading.</p></div>
          <button onClick={logout} className="flex items-center gap-2 rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "#34453a" }}><LogOut size={16}/> <span className="hidden sm:inline">Sign out</span></button>
        </header>
        <section className="mt-6 rounded-2xl border p-4 sm:p-5" style={{ background: "#171e19", borderColor: "#2c3a30" }}>
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3"><div className="rounded-xl p-2" style={{ background: "#173e2b", color: "#9fe0b6" }}><BookOpen size={20}/></div><div><h2 className="font-semibold">Backblaze B2 PDFs</h2><p className="text-xs" style={{ color: "#aab8ad" }}>{books.length} files found in your configured bucket</p></div></div>
            <button onClick={() => void loadBooks()} disabled={loading} className="rounded-xl border p-2" style={{ borderColor: "#34453a" }} aria-label="Refresh files"><RefreshCw size={17} className={loading ? "animate-spin" : ""}/></button>
          </div>
          {error && <div className="mt-4 flex gap-2 rounded-xl border border-red-900 bg-red-950/40 p-3 text-sm text-red-200"><AlertCircle size={17} className="shrink-0"/>{error}</div>}
          {notice && <div className="mt-4 flex gap-2 rounded-xl border p-3 text-sm" style={{ borderColor: "#315c40", background: "#142b1c", color: "#b9edc7" }}><CheckCircle2 size={17}/>{notice}</div>}
          <div className="mt-4 space-y-2">
            {loading && <p className="py-8 text-center text-sm" style={{ color: "#aab8ad" }}>Reading your B2 bucket…</p>}
            {!loading && books.length === 0 && <p className="py-8 text-center text-sm" style={{ color: "#aab8ad" }}>No PDFs found in this bucket.</p>}
            {books.map(book => <label key={book.object_key} className="flex cursor-pointer items-start gap-3 rounded-xl border p-3 sm:p-4" style={{ background: selected.includes(book.object_key) ? "#1d3023" : "#121914", borderColor: selected.includes(book.object_key) ? "#6aa87b" : "#2c3a30" }}>
              <input type="checkbox" checked={selected.includes(book.object_key)} onChange={() => toggle(book.object_key)} className="mt-1 h-4 w-4 accent-green-400"/>
              <span className="min-w-0 flex-1"><span className="block break-words text-sm font-medium">{book.file_name}</span><span className="mt-1 block break-all text-xs" style={{ color: "#93a397" }}>{book.object_key}</span></span>
              <span className="shrink-0 text-xs" style={{ color: "#aab8ad" }}>{formatSize(book.size_bytes)}</span>
            </label>)}
          </div>
          {progress && <div className="mt-4 rounded-xl border p-4" style={{ borderColor: "#496b52", background: "#111b14" }}>
            <div className="flex items-center justify-between gap-3 text-sm"><span className="font-medium">{progress.title}</span><span style={{ color: "#b9edc7" }}>{progress.pages_done} / {progress.pages_total} pages</span></div>
            <div className="mt-3 h-2 overflow-hidden rounded-full" style={{ background: "#29372d" }}><div className="h-full rounded-full transition-all" style={{ width: `${progress.pages_total ? Math.round(progress.pages_done / progress.pages_total * 100) : 0}%`, background: "#9fe0b6" }}/></div>
            <p className="mt-2 text-xs" style={{ color: "#aab8ad" }}>Processing in resumable batches. Keep this admin page open until the import completes.</p>
          </div>}
          <div className="mt-5 flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-center sm:justify-between" style={{ borderColor: "#2b382f" }}>
            <p className="text-xs" style={{ color: "#aab8ad" }}>{selected.length} selected · Existing B2 objects stay untouched</p>
            <button onClick={() => void importSelected()} disabled={busy || selected.length === 0} className="flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold disabled:opacity-40" style={{ background: "#a7e0b8", color: "#102116" }}><UploadCloud size={17}/>{busy ? "Importing…" : "Import selected books"}</button>
          </div>
        </section>
        {results.length > 0 && <section className="mt-6 rounded-2xl border p-4 sm:p-5" style={{ background: "#171e19", borderColor: "#2c3a30" }}><div className="mb-4 flex items-center gap-2"><ShieldCheck size={19} style={{ color: "#9fe0b6" }}/><h2 className="font-semibold">Import report</h2></div>{results.map(result => <div key={result.source_id} className="border-t py-3 first:border-0" style={{ borderColor: "#2b382f" }}><p className="break-words text-sm font-medium">{result.title}</p><div className="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-4"><Stat label="Pages" value={result.page_count}/><Stat label="Text extracted" value={result.pages_with_selectable_text}/><Stat label="OCR needed" value={result.pages_requiring_ocr}/><Stat label="Saved" value={result.pages_saved}/></div></div>)}<p className="mt-3 text-xs" style={{ color: "#d6b87c" }}>Scanned pages are flagged for OCR; they are not yet searchable until OCR and review are completed.</p></section>}
        <p className="mt-5 text-center text-xs" style={{ color: "#738278" }}>Private admin · Server-side credentials · Original B2 files are never overwritten</p>
      </div>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl p-3" style={{ background: "#111713" }}><p className="text-xs" style={{ color: "#93a397" }}>{label}</p><p className="mt-1 text-lg font-semibold">{value}</p></div>;
}
