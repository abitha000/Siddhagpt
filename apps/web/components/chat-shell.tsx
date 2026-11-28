"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowUp, Menu, Mic, Paperclip, Plus, Sparkles, UserRound, X } from "lucide-react";

type Message = { id: string; role: "user" | "assistant"; content: string };

export default function ChatShell() {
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

    const previous = messages.slice(-16).map(({ role, content }) => ({ role, content }));
    setMessages((current) => [...current, { id: crypto.randomUUID(), role: "user", content: text }]);
    setQuestion("");
    setSending(true);
    setNotice("");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          question: text,
          mode: "auto",
          language: "ta",
          answer_format: "auto",
          history: previous,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error ?? data.detail ?? "இந்த நேரத்தில் பதில் உருவாக்க முடியவில்லை.");
      }
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "assistant", content: data.answer },
      ]);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "இணைப்பில் சிக்கல் ஏற்பட்டது.");
    } finally {
      setSending(false);
      textareaRef.current?.focus();
    }
  }

  function startNewChat() {
    setMessages([]);
    setNotice("");
    setDrawerOpen(false);
    setQuestion("");
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <button className="icon-button" aria-label="Open navigation" onClick={() => setDrawerOpen(true)}>
          <Menu size={22} />
        </button>
        <Link className="brand" href="/" aria-label="SiddhaGPT home">
          <span className="brand-mark"><span /></span>
          <span>Siddha<span className="brand-gold">GPT</span></span>
        </Link>
        <button className="icon-button profile-button" aria-label="Profile">
          <UserRound size={20} />
        </button>
      </header>

      <div className={drawerOpen ? "drawer-backdrop visible" : "drawer-backdrop"} onClick={() => setDrawerOpen(false)} />
      <aside className={drawerOpen ? "sidebar open" : "sidebar"} aria-hidden={!drawerOpen}>
        <div className="sidebar-head">
          <span className="sidebar-brand">Siddha<span>GPT</span></span>
          <button className="icon-button" aria-label="Close navigation" onClick={() => setDrawerOpen(false)}><X size={20} /></button>
        </div>
        <button className="new-chat" onClick={startNewChat}><Plus size={18} /> புதிய உரையாடல்</button>
        <div className="sidebar-section-label">உரையாடல்கள்</div>
        {messages.length > 0 ? (
          <button className="history-item" onClick={() => setDrawerOpen(false)}>
            <span className="history-dot" /> {messages.find((item) => item.role === "user")?.content ?? "தற்போதைய உரையாடல்"}
          </button>
        ) : (
          <p className="empty-history">உங்கள் உரையாடல்கள் இங்கே தோன்றும்</p>
        )}
        <div className="sidebar-footer">
          <div className="sidebar-note">BSMS மாணவர்களுக்கான அறிவுத் துணை</div>
          <div className="profile-row"><span className="avatar">S</span><span><strong>மாணவர்</strong><small>SiddhaGPT</small></span></div>
        </div>
      </aside>

      <section className={messages.length === 0 ? "conversation conversation-empty" : "conversation"}>
        {messages.length === 0 ? (
          <div className="welcome">
            <div className="welcome-symbol"><Sparkles size={20} /></div>
            <p className="eyebrow">SIDDHA INTELLIGENCE</p>
            <h1>வணக்கம். <span>என்ன தெரிந்துகொள்ள விரும்புகிறீர்கள்?</span></h1>
            <p className="welcome-copy">சித்த மருத்துவத்தின் ஆழமான அறிவிலிருந்து நவீன ஆய்வுகள் வரை — உங்கள் கேள்வியைக் கேளுங்கள்.</p>
          </div>
        ) : (
          <div className="messages">
            {messages.map((message) => (
              <article key={message.id} className={message.role === "user" ? "message user-message" : "message assistant-message"}>
                {message.role === "assistant" && <div className="assistant-avatar"><span className="brand-mark mini"><span /></span></div>}
                <div className="message-content">
                  {message.role === "assistant" && <div className="message-label">Siddha<span>GPT</span></div>}
                  <p>{message.content}</p>
                </div>
              </article>
            ))}
            {sending && <div className="thinking"><span /><span /><span /> <small>பதில் தயாராகிறது…</small></div>}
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
            placeholder="எதையும் கேளுங்கள்…"
            rows={1}
            aria-label="Ask SiddhaGPT"
          />
          <div className="composer-actions">
            <div className="composer-tools">
              <button type="button" className="tool-button" aria-label="Attach a file" title="கோப்பு பதிவேற்றம் விரைவில்"><Paperclip size={19} /></button>
              <button type="button" className="tool-button voice-button" aria-label="Voice input coming soon" title="குரல் உள்ளீடு விரைவில்"><Mic size={19} /></button>
            </div>
            <button className="send-button" type="submit" disabled={!question.trim() || sending} aria-label="Send message">
              <ArrowUp size={20} />
            </button>
          </div>
        </form>
        <p className="disclaimer">கல்வி மற்றும் ஆய்வு நோக்கத்திற்கான உதவியாளர் · மருத்துவ முடிவுகளுக்கு நிபுணர் ஆலோசனை அவசியம்</p>
      </footer>
    </main>
  );
}
