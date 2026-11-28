"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import {
  ArrowUp, BookOpen, ChevronDown, Menu, MessageSquarePlus, Mic,
  Paperclip, PanelLeftClose, Search, Settings2, Sparkles, X,
} from "lucide-react";

type Mode = "siddha" | "dual" | "modern";
type Message = { id: string; role: "user" | "assistant"; content: string };

const modeLabels: Record<Mode, string> = {
  siddha: "சித்தம்",
  dual: "சித்தம் + நவீனம்",
  modern: "நவீன மருத்துவம்",
};

export default function ChatShell() {
  const [mode, setMode] = useState<Mode>("siddha");
  const [modeOpen, setModeOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), [messages, sending]);

  async function submitQuestion(event?: FormEvent) {
    event?.preventDefault();
    const text = question.trim();
    if (!text || sending) return;

    const userMessage: Message = { id: crypto.randomUUID(), role: "user", content: text };
    setMessages((current) => [...current, userMessage]);
    setQuestion("");
    setSending(true);
    setNotice("");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          question: text,
          mode,
          language: "ta",
          answer_format: "auto",
          history: messages.slice(-12).map(({ role, content }) => ({ role, content })),
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error ?? "இந்த நேரத்தில் பதில் உருவாக்க முடியவில்லை.");
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", content: data.answer },
      ]);
    } catch (error) {
      const message = error instanceof Error ? error.message : "இணைப்பில் சிக்கல் ஏற்பட்டது.";
      setNotice(message);
    } finally {
      setSending(false);
      textareaRef.current?.focus();
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <button className="icon-button menu-button" aria-label="Open menu" onClick={() => setDrawerOpen(true)}>
          <Menu size={21} />
        </button>
        <a className="brand" href="/" aria-label="SiddhaGPT home">
          <span className="brand-mark"><span /></span>
          <span>Siddha<span className="brand-light">GPT</span></span>
        </a>
        <div className="topbar-right">
          <div className="mode-wrap">
            <button className="mode-trigger" onClick={() => setModeOpen((open) => !open)} aria-expanded={modeOpen}>
              {modeLabels[mode]} <ChevronDown size={15} />
            </button>
            {modeOpen && (
              <div className="mode-menu">
                {(Object.keys(modeLabels) as Mode[]).map((key) => (
                  <button key={key} className={mode === key ? "mode-option selected" : "mode-option"} onClick={() => { setMode(key); setModeOpen(false); }}>
                    <span>{modeLabels[key]}</span>{mode === key && <span className="check">✓</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </header>

      <div className={drawerOpen ? "drawer-backdrop visible" : "drawer-backdrop"} onClick={() => setDrawerOpen(false)} />
      <aside className={drawerOpen ? "sidebar open" : "sidebar"}>
        <div className="sidebar-head">
          <span className="sidebar-label">SIDDHAGPT</span>
          <button className="icon-button" aria-label="Close menu" onClick={() => setDrawerOpen(false)}><PanelLeftClose size={19} /></button>
        </div>
        <button className="new-chat" onClick={() => { setMessages([]); setNotice(""); setDrawerOpen(false); }}>
          <MessageSquarePlus size={17} /> புதிய உரையாடல்
        </button>
        <div className="sidebar-links">
          <button onClick={() => setDrawerOpen(false)}><Search size={17} /> தேடல்</button>
          <button onClick={() => setDrawerOpen(false)}><BookOpen size={17} /> கற்றல் நூலகம்</button>
        </div>
        <div className="sidebar-bottom">
          <button onClick={() => setDrawerOpen(false)}><Settings2 size={17} /> அமைப்புகள்</button>
          <div className="profile-row"><span className="avatar">S</span><span><strong>Student</strong><small>BSMS learner</small></span></div>
        </div>
      </aside>

      <section className="conversation">
        {messages.length === 0 ? (
          <div className="welcome">
            <div className="welcome-symbol"><Sparkles size={21} /></div>
            <p className="eyebrow">BSMS STUDENT LEARNING COMPANION</p>
            <h1>வணக்கம். <span>என்ன கற்க விரும்புகிறீர்கள்?</span></h1>
            <p className="welcome-copy">சித்த மருத்துவத்தின் அடிப்படைகள் முதல் ஆய்வு வரை — உங்கள் கேள்வியிலிருந்து தொடங்கலாம்.</p>
            <div className="prompt-hint">எடுத்துக்காட்டாக, <button onClick={() => { setQuestion("முக்குற்றம் என்றால் என்ன? 10 மதிப்பெண் விடையாக விளக்கவும்."); textareaRef.current?.focus(); }}>“முக்குற்றம் — 10 மதிப்பெண் விடை”</button></div>
          </div>
        ) : (
          <div className="messages">
            {messages.map((message) => (
              <article key={message.id} className={message.role === "user" ? "message user-message" : "message assistant-message"}>
                {message.role === "assistant" && <div className="assistant-avatar"><span className="brand-mark small"><span /></span></div>}
                <div className="message-content">
                  {message.role === "assistant" && <div className="message-label">SiddhaGPT</div>}
                  <p>{message.content}</p>
                </div>
              </article>
            ))}
            {sending && <div className="thinking"><span /><span /><span /> <small>சிந்திக்கிறது…</small></div>}
            <div ref={bottomRef} />
          </div>
        )}
        {notice && <div className="notice" role="status">{notice}</div>}
      </section>

      <footer className="composer-area">
        <form className="composer" onSubmit={submitQuestion}>
          <textarea
            ref={textareaRef}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void submitQuestion(); } }}
            placeholder="உங்கள் கேள்வியைக் கேளுங்கள்…"
            rows={1}
            aria-label="Ask SiddhaGPT"
          />
          <div className="composer-actions">
            <div className="composer-tools">
              <button type="button" className="tool-button" aria-label="Attach file" title="Document and image upload will be enabled in a later milestone"><Paperclip size={18} /></button>
              <button type="button" className="tool-button voice-button" aria-label="Voice input (coming soon)" title="Voice input coming soon"><Mic size={18} /></button>
              <span className="composer-mode">{modeLabels[mode]}</span>
            </div>
            <button className="send-button" type="submit" disabled={!question.trim() || sending} aria-label="Send message">
              <ArrowUp size={19} />
            </button>
          </div>
        </form>
        <p className="disclaimer">SiddhaGPT கல்வி நோக்கத்திற்கான உதவியாளர். மருத்துவ முடிவுகளுக்கு தகுதியான மருத்துவரை அணுகவும்.</p>
      </footer>

      <button className="mobile-close" aria-label="Close mode menu" onClick={() => setModeOpen(false)}><X size={16} /></button>
    </main>
  );
}
