"use client";

import { useCallback, useEffect, useState } from "react";
import { BookOpen, LockKeyhole, RefreshCw, ShieldCheck, UploadCloud, LogOut, AlertCircle, CheckCircle2, ChevronLeft, ChevronRight, Eye, Check } from "lucide-react";

type Book = { object_key: string; file_name: string; size_bytes: number; last_modified?: string | null };
type ImportResult = { title: string; page_count: number; pages_saved: number; pages_with_selectable_text: number; pages_requiring_ocr: number; source_id: string };
type ImportProgress = { title: string; pages_done: number; pages_total: number; status: string; ocrConfigured?: boolean };
type BookVersion = {
  version_id: string; source_id: string; title: string; rights_status: string; ingestion_status: string;
  page_count: number; verified: number; needs_review: number; pending: number; rejected: number; imported_pages: number;
};
type ReviewPage = {
  page_id: string; page_number: number; ocr_text: string | null; final_text: string | null;
  review_status: string; extraction_method: string | null;
};

const RIGHTS_OPTIONS = [
  { value: "unknown", label: "Unknown — not used in answers" },
  { value: "public_domain", label: "Public domain — allowed in answers" },
  { value: "licensed", label: "Licensed — allowed in answers" },
  { value: "permission_granted", label: "Permission granted — allowed in answers" },
  { value: "restricted", label: "Restricted — not used in answers" },
];
const REVIEW_FILTERS = [
  { value: "needs_review", label: "Needs review" },
  { value: "pending", label: "Pending (no text)" },
  { value: "verified", label: "Verified" },
  { value: "rejected", label: "Rejected" },
  { value: "all", label: "All pages" },
];
const REVIEW_PAGE_SIZE = 20;

function rightsLabel(value: string) {
  return RIGHTS_OPTIONS.find(option => option.value === value)?.label ?? value;
}

function filterCount(version: BookVersion, filter: string) {
  if (filter === "needs_review") return version.needs_review;
  if (filter === "pending") return version.pending;
  if (filter === "verified") return version.verified;
  if (filter === "rejected") return version.rejected;
  return version.imported_pages;
}

function formatSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function AdminPage() {
  const [password, setPassword] = useState("");
  const [authenticated, setAuthenticated] = useState(false);
  const [books, setBooks] = useState<Book[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [rightsStatus, setRightsStatus] = useState("unknown");
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [results, setResults] = useState<ImportResult[]>([]);
  const [progress, setProgress] = useState<ImportProgress | null>(null);

  const [versions, setVersions] = useState<BookVersion[]>([]);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState<BookVersion | null>(null);
  const [reviewFilter, setReviewFilter] = useState("needs_review");
  const [reviewOffset, setReviewOffset] = useState(0);
  const [reviewPages, setReviewPages] = useState<ReviewPage[]>([]);
  const [pageTexts, setPageTexts] = useState<Record<string, string>>({});
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewBusy, setReviewBusy] = useState<string>("");
  const [reviewError, setReviewError] = useState("");
  const [reviewNotice, setReviewNotice] = useState("");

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

  const loadVersions = useCallback(async () => {
    setVersionsLoading(true); setError("");
    try {
      const response = await fetch("/admin/api/knowledge?view=versions", { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Could not load library books.");
      const items: BookVersion[] = data.items || [];
      setVersions(items);
      setSelectedVersion(current => current ? items.find(item => item.version_id === current.version_id) ?? current : current);
    } catch (e) { setError(e instanceof Error ? e.message : "Something went wrong."); }
    finally { setVersionsLoading(false); }
  }, []);

  const loadReviewPages = useCallback(async (versionId: string, filter: string, offset: number) => {
    setReviewLoading(true); setReviewError("");
    try {
      const query = new URLSearchParams({ view: "pages", version_id: versionId, limit: String(REVIEW_PAGE_SIZE), offset: String(offset) });
      if (filter !== "all") query.set("review_status", filter);
      const response = await fetch(`/admin/api/knowledge?${query.toString()}`, { cache: "no-store" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Could not load pages.");
      const items: ReviewPage[] = data.items || [];
      setReviewPages(items);
      setPageTexts(Object.fromEntries(items.map(page => [page.page_id, page.final_text ?? page.ocr_text ?? ""])));
    } catch (e) { setReviewError(e instanceof Error ? e.message : "Could not load pages."); setReviewPages([]); }
    finally { setReviewLoading(false); }
  }, []);

  useEffect(() => { if (authenticated) { void loadBooks(); void loadVersions(); } }, [authenticated, loadBooks, loadVersions]);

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
          body: JSON.stringify({ object_key, rights_status: rightsStatus }),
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
          setProgress({
            title: data.title || job.title || object_key,
            pages_done: data.pages_done || 0,
            pages_total: data.pages_total || job.page_count || 0,
            status: state,
            ocrConfigured: typeof data.ocr_configured === "boolean" ? data.ocr_configured : undefined,
          });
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
      void loadVersions();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Import failed.");
    } finally { setBusy(false); }
  }

  async function saveRights(version: BookVersion, value: string) {
    setError(""); setNotice(""); setVersionsLoading(true);
    try {
      const response = await fetch("/admin/api/knowledge", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ action: "rights", source_id: version.source_id, rights_status: value }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Could not save rights status.");
      setNotice(`Rights status for "${version.title}" set to: ${rightsLabel(value)}.`);
      await loadVersions();
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save rights status."); }
    finally { setVersionsLoading(false); }
  }

  async function openReview(version: BookVersion, filter = reviewFilter) {
    setSelectedVersion(version); setReviewFilter(filter); setReviewOffset(0);
    setReviewNotice(""); setReviewError("");
    await loadReviewPages(version.version_id, filter, 0);
  }

  async function changeReviewFilter(filter: string) {
    if (!selectedVersion) return;
    setReviewFilter(filter); setReviewOffset(0); setReviewNotice(""); setReviewError("");
    await loadReviewPages(selectedVersion.version_id, filter, 0);
  }

  async function changeReviewPage(delta: number) {
    if (!selectedVersion) return;
    const next = Math.max(0, reviewOffset + delta * REVIEW_PAGE_SIZE);
    setReviewOffset(next); setReviewNotice(""); setReviewError("");
    await loadReviewPages(selectedVersion.version_id, reviewFilter, next);
  }

  async function verifyPage(page: ReviewPage) {
    if (!selectedVersion) return;
    const text = pageTexts[page.page_id] ?? "";
    if (!text.trim()) { setReviewError(`Page ${page.page_number} has no text. Type the page text before you verify it.`); return; }
    setReviewBusy(page.page_id); setReviewError(""); setReviewNotice("");
    try {
      const response = await fetch("/admin/api/knowledge", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ action: "review-page", page_id: page.page_id, review_status: "verified", final_text: text, reviewed_by: "admin" }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Could not verify page.");
      setReviewPages(current => current.map(item => item.page_id === page.page_id ? { ...item, final_text: text, review_status: "verified" } : item));
      setReviewNotice(`Page ${page.page_number} verified. It can now be used in answers when the book rights allow it.`);
      void loadVersions();
    } catch (e) { setReviewError(e instanceof Error ? e.message : "Could not verify page."); }
    finally { setReviewBusy(""); }
  }

  async function verifyAll(version: BookVersion) {
    const pendingWithText = version.needs_review;
    if (pendingWithText === 0) return;
    const ok = window.confirm(
      `Mark ${pendingWithText} page(s) of "${version.title}" as verified using the OCR text as final text?\n\nOnly do this after you checked the OCR text for accuracy.`
    );
    if (!ok) return;
    setReviewBusy("all"); setError(""); setNotice(""); setReviewError(""); setReviewNotice("");
    try {
      const response = await fetch("/admin/api/knowledge", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ action: "verify-all", version_id: version.version_id, reviewed_by: "admin" }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Could not verify pages.");
      setNotice(`Verified ${data.verified} page(s) of "${version.title}".`);
      await loadVersions();
      if (selectedVersion?.version_id === version.version_id) {
        await loadReviewPages(version.version_id, reviewFilter, reviewOffset);
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Could not verify pages."); }
    finally { setReviewBusy(""); }
  }

  async function logout() {
    await fetch("/admin/api/auth", { method: "DELETE" });
    setAuthenticated(false); setBooks([]); setSelected([]); setVersions([]); setSelectedVersion(null); setReviewPages([]);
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

  const reviewTotal = selectedVersion ? filterCount(selectedVersion, reviewFilter) : 0;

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
          {notice && <div className="mt-4 flex gap-2 rounded-xl border p-3 text-sm" style={{ borderColor: "#315c40", background: "#142b1c", color: "#b9edc7" }}><CheckCircle2 size={17} className="shrink-0"/>{notice}</div>}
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
            <p className="mt-2 text-xs" style={{ color: "#aab8ad" }}>Processing in resumable batches, including OCR for scanned pages. Keep this admin page open until the import completes.</p>
            {progress.ocrConfigured === false && <p className="mt-2 text-xs" style={{ color: "#e8cf9a" }}>OCR is not configured on the server. Add GEMINI_API_KEY so scanned pages can be read automatically.</p>}
          </div>}
          <div className="mt-5 border-t pt-4" style={{ borderColor: "#2b382f" }}>
            <label htmlFor="import-rights" className="block text-sm font-medium">Book rights status</label>
            <p className="mt-1 text-xs" style={{ color: "#aab8ad" }}>Only books marked public domain, licensed, or permission granted can be used in answers.</p>
            <select id="import-rights" value={rightsStatus} onChange={e => setRightsStatus(e.target.value)} className="mt-2 w-full rounded-xl border px-3 py-2.5 text-sm outline-none" style={{ background: "#0f1511", borderColor: "#34453a", color: "white" }}>
              {RIGHTS_OPTIONS.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </div>
          <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs" style={{ color: "#aab8ad" }}>{selected.length} selected · Existing B2 objects stay untouched</p>
            <button onClick={() => void importSelected()} disabled={busy || selected.length === 0} className="flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold disabled:opacity-40" style={{ background: "#a7e0b8", color: "#102116" }}><UploadCloud size={17}/>{busy ? "Importing…" : "Import selected books"}</button>
          </div>
        </section>

        {results.length > 0 && <section className="mt-6 rounded-2xl border p-4 sm:p-5" style={{ background: "#171e19", borderColor: "#2c3a30" }}><div className="mb-4 flex items-center gap-2"><ShieldCheck size={19} style={{ color: "#9fe0b6" }}/><h2 className="font-semibold">Import report</h2></div>{results.map(result => <div key={result.source_id} className="border-t py-3 first:border-0" style={{ borderColor: "#2b382f" }}><p className="break-words text-sm font-medium">{result.title}</p><div className="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-4"><Stat label="Pages" value={result.page_count}/><Stat label="Text available" value={result.pages_with_selectable_text}/><Stat label="No text" value={result.pages_requiring_ocr}/><Stat label="Saved" value={result.pages_saved}/></div></div>)}<p className="mt-3 text-xs" style={{ color: "#d6b87c" }}>Scanned pages get automatic OCR. OCR text is not perfect, so pages stay unsearchable until you review and verify them below.</p></section>}

        <section className="mt-6 rounded-2xl border p-4 sm:p-5" style={{ background: "#171e19", borderColor: "#2c3a30" }}>
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3"><div className="rounded-xl p-2" style={{ background: "#173e2b", color: "#9fe0b6" }}><ShieldCheck size={20}/></div><div><h2 className="font-semibold">Books in the knowledge base</h2><p className="text-xs" style={{ color: "#aab8ad" }}>Set rights and verify pages. Verified pages with allowed rights become searchable.</p></div></div>
            <button onClick={() => void loadVersions()} disabled={versionsLoading} className="rounded-xl border p-2" style={{ borderColor: "#34453a" }} aria-label="Refresh books"><RefreshCw size={17} className={versionsLoading ? "animate-spin" : ""}/></button>
          </div>
          {!versionsLoading && versions.length === 0 && <p className="py-6 text-center text-sm" style={{ color: "#aab8ad" }}>No imported books yet.</p>}
          <div className="mt-4 space-y-3">
            {versions.map(version => <div key={version.version_id} className="rounded-xl border p-3 sm:p-4" style={{ background: "#121914", borderColor: selectedVersion?.version_id === version.version_id ? "#6aa87b" : "#2c3a30" }}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="break-words text-sm font-medium">{version.title}</p>
                  <p className="mt-1 text-xs" style={{ color: "#93a397" }}>{version.imported_pages} of {version.page_count} pages saved · status: {version.ingestion_status}</p>
                </div>
                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="rounded-full px-2.5 py-1" style={{ background: "#142b1c", color: "#b9edc7" }}>Verified {version.verified}</span>
                  <span className="rounded-full px-2.5 py-1" style={{ background: "#2a2416", color: "#e8cf9a" }}>Needs review {version.needs_review}</span>
                  <span className="rounded-full px-2.5 py-1" style={{ background: "#242424", color: "#b9b9b9" }}>No text {version.pending}</span>
                  {version.rejected > 0 && <span className="rounded-full px-2.5 py-1" style={{ background: "#2c1616", color: "#f0aaaa" }}>Rejected {version.rejected}</span>}
                </div>
              </div>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                <select aria-label={`Rights status for ${version.title}`} value={version.rights_status} onChange={e => void saveRights(version, e.target.value)} disabled={versionsLoading} className="w-full rounded-xl border px-3 py-2 text-xs outline-none sm:flex-1" style={{ background: "#0f1511", borderColor: "#34453a", color: "white" }}>
                  {RIGHTS_OPTIONS.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
                </select>
                <button onClick={() => void openReview(version)} className="flex items-center justify-center gap-2 rounded-xl border px-4 py-2 text-xs font-medium" style={{ borderColor: "#4d6a56", color: "#d7f0de" }}><Eye size={15}/> Review pages</button>
                <button onClick={() => void verifyAll(version)} disabled={reviewBusy === "all" || version.needs_review === 0} className="flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold disabled:opacity-40" style={{ background: "#a7e0b8", color: "#102116" }}><Check size={15}/> Verify all with text ({version.needs_review})</button>
              </div>
            </div>)}
          </div>

          {selectedVersion && <div className="mt-5 rounded-xl border p-3 sm:p-4" style={{ background: "#111713", borderColor: "#3a5041" }}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div><h3 className="text-sm font-semibold">Review pages · {selectedVersion.title}</h3><p className="mt-1 text-xs" style={{ color: "#aab8ad" }}>Correct the OCR text, then verify the page. Verified pages are searchable only when the book rights allow it.</p></div>
              <select aria-label="Page filter" value={reviewFilter} onChange={e => void changeReviewFilter(e.target.value)} className="rounded-xl border px-3 py-2 text-xs outline-none" style={{ background: "#0f1511", borderColor: "#34453a", color: "white" }}>
                {REVIEW_FILTERS.map(option => <option key={option.value} value={option.value}>{option.label} ({filterCount(selectedVersion, option.value)})</option>)}
              </select>
            </div>
            {reviewError && <div className="mt-3 flex gap-2 rounded-xl border border-red-900 bg-red-950/40 p-3 text-sm text-red-200"><AlertCircle size={17} className="shrink-0"/>{reviewError}</div>}
            {reviewNotice && <div className="mt-3 flex gap-2 rounded-xl border p-3 text-sm" style={{ borderColor: "#315c40", background: "#142b1c", color: "#b9edc7" }}><CheckCircle2 size={17} className="shrink-0"/>{reviewNotice}</div>}
            {reviewLoading && <p className="py-6 text-center text-sm" style={{ color: "#aab8ad" }}>Loading pages…</p>}
            {!reviewLoading && reviewPages.length === 0 && <p className="py-6 text-center text-sm" style={{ color: "#aab8ad" }}>No pages in this list.</p>}
            <div className="mt-3 space-y-3">
              {reviewPages.map(page => <div key={page.page_id} className="rounded-xl border p-3" style={{ background: "#171e19", borderColor: "#2c3a30" }}>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-medium">Page {page.page_number}</span>
                  <span style={{ color: page.review_status === "verified" ? "#9fe0b6" : "#e8cf9a" }}>{page.review_status}{page.extraction_method ? ` · ${page.extraction_method}` : ""}</span>
                </div>
                <textarea
                  aria-label={`Text for page ${page.page_number}`}
                  value={pageTexts[page.page_id] ?? ""}
                  onChange={e => setPageTexts(current => ({ ...current, [page.page_id]: e.target.value }))}
                  rows={8}
                  className="mt-2 w-full rounded-xl border p-3 text-sm leading-6 outline-none"
                  style={{ background: "#0f1511", borderColor: "#34453a", color: "#edf3ed" }}
                  placeholder="No text yet. Type the page text to make this page usable."
                />
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs" style={{ color: "#93a397" }}>{(pageTexts[page.page_id] ?? "").length} characters</span>
                  {page.review_status === "verified"
                    ? <button onClick={() => void verifyPage(page)} disabled={reviewBusy === page.page_id} className="rounded-xl border px-4 py-2 text-xs font-medium disabled:opacity-40" style={{ borderColor: "#4d6a56", color: "#d7f0de" }}>{reviewBusy === page.page_id ? "Saving…" : "Save changes"}</button>
                    : <button onClick={() => void verifyPage(page)} disabled={reviewBusy === page.page_id || !(pageTexts[page.page_id] ?? "").trim()} className="rounded-xl px-4 py-2 text-xs font-semibold disabled:opacity-40" style={{ background: "#a7e0b8", color: "#102116" }}>{reviewBusy === page.page_id ? "Saving…" : "Save & verify page"}</button>}
                </div>
              </div>)}
            </div>
            {reviewTotal > REVIEW_PAGE_SIZE && <div className="mt-4 flex items-center justify-between gap-3 text-xs" style={{ color: "#aab8ad" }}>
              <button onClick={() => void changeReviewPage(-1)} disabled={reviewOffset === 0 || reviewLoading} className="flex items-center gap-1 rounded-xl border px-3 py-2 disabled:opacity-40" style={{ borderColor: "#34453a" }}><ChevronLeft size={15}/> Previous</button>
              <span>Pages {reviewOffset + 1}–{Math.min(reviewOffset + REVIEW_PAGE_SIZE, reviewTotal)} of {reviewTotal}</span>
              <button onClick={() => void changeReviewPage(1)} disabled={reviewOffset + REVIEW_PAGE_SIZE >= reviewTotal || reviewLoading} className="flex items-center gap-1 rounded-xl border px-3 py-2 disabled:opacity-40" style={{ borderColor: "#34453a" }}>Next <ChevronRight size={15}/></button>
            </div>}
          </div>}
        </section>

        <p className="mt-5 text-center text-xs" style={{ color: "#738278" }}>Private admin · Server-side credentials · Original B2 files are never overwritten</p>
      </div>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl p-3" style={{ background: "#111713" }}><p className="text-xs" style={{ color: "#93a397" }}>{label}</p><p className="mt-1 text-lg font-semibold">{value}</p></div>;
}
