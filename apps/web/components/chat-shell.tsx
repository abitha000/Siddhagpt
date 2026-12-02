"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  BookOpen,
  Check,
  Copy,
  LogIn,
  LogOut,
  Menu,
  Moon,
  Plus,
  RotateCcw,
  Sun,
  User,
  X,
} from "lucide-react";

type Role = "user" | "assistant";

interface Message {
  id: string;
  role: Role;
  content: string;
  grounded?: boolean;
}

function PalmLeafIcon({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M4 7.5C7.5 6 16.5 6 20 7.5v9C16.5 15 7.5 15 4 16.5v-9Z" />
      <path d="M8 7v9" />
      <path d="M16 7v9" />
      <circle cx="8" cy="11.5" r="0.8" fill="currentColor" />
      <circle cx="16" cy="11.5" r="0.8" fill="currentColor" />
      <path d="M10.5 10.5h3" />
      <path d="M10.5 13h3" />
    </svg>
  );
}

const SUGGESTIONS = [
  {
    title: "வாதம், பித்தம், கபம்",
    subtitle: "Mukutram — Three Humors",
    prompt: "சித்த மருத்துவத்தில் வாதம், பித்தம், கபம் ஆகிய முக்குற்றங்களை எளிமையாக விளக்குங்கள்.",
  },
  {
    title: "வர்மப் புள்ளிகள்",
    subtitle: "Varmam & Clinical Safety",
    prompt: "வர்ம மருத்துவத்தில் முக்கிய வர்மப் புள்ளிகள் மற்றும் பாதுகாப்பு நெறிமுறைகள் என்ன?",
  },
  {
    title: "Siddha vs Modern",
    subtitle: "Integrated Pathophysiology",
    prompt: "நீரிழிவு (Madhumegam / Diabetes Mellitus) பற்றி சித்த மற்றும் நவீன மருத்துவ ஒப்பீடு தருக.",
  },
  {
    title: "Exam Revision (Tanglish / EN)",
    subtitle: "BSMS 10-Mark Answer",
    prompt: "Arusuvai (6 tastes) oda medicinal properties ah BSMS exam ku short ah sollunga.",
  },
];

export function ChatShell() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const [darkMode, setDarkMode] = useState(false);

  // Account Sign In / Sign Up state
  const [authOpen, setAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"signin" | "signup">("signin");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [userEmail, setUserEmail] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  const scrollToBottom = (smooth = true) => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollTo({
      top: el.scrollHeight,
      behavior: smooth ? "smooth" : "auto",
    });
  };

  useEffect(() => {
    scrollToBottom(true);
  }, [messages, isLoading]);

  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setShowScrollBtn(distanceFromBottom > 140);
  };

  const adjustTextarea = () => {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = `${Math.min(ta.scrollHeight, 150)}px`;
  };

  const sendMessage = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim();
    if (!text || isLoading) return;

    const userMsg: Message = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
    };

    const nextMessages = [...messages, userMsg];
    setMessages(nextMessages);
    if (!textOverride) {
      setInput("");
      if (textareaRef.current) textareaRef.current.style.height = "auto";
    }
    setIsLoading(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          message: text,
          language: "auto",
          perspective: "auto",
          history: nextMessages.slice(-8).map((m) => ({
            role: m.role,
            content: m.content,
          })),
        }),
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.error || "Unable to reach SiddhaGPT right now.");
      }

      const assistantMsg: Message = {
        id: `a-${Date.now()}`,
        role: "assistant",
        content: data.answer || data.reply || "பதில் பெற முடியவில்லை.",
        grounded: Boolean(data.grounded),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Something went wrong. Please try again.";
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          content: `⚠️ ${message}`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = async (id: string, content: string) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleRegenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (!lastUser || isLoading) return;
    setMessages((prev) => {
      const idx = prev.findLastIndex((m) => m.role === "user");
      return idx >= 0 ? prev.slice(0, idx) : prev;
    });
    void sendMessage(lastUser.content);
  };

  const startNewChat = () => {
    setMessages([]);
    setInput("");
    setDrawerOpen(false);
  };

  const handleEmailAuth = (e: React.FormEvent) => {
    e.preventDefault();
    if (!authEmail.trim()) return;
    setUserEmail(authEmail.trim());
    setAuthOpen(false);
    setAuthPassword("");
  };

  const handleGoogleAuth = () => {
    setUserEmail("student@siddhagpt.app");
    setAuthOpen(false);
  };

  const isWelcome = messages.length === 0;

  return (
    <div
      className={`flex h-[100dvh] w-full overflow-hidden ${
        isWelcome ? "hero-espresso-wave" : "surface-cream-white"
      }`}
      style={{ color: "var(--text-primary)" }}
    >
      {/* Full-Screen Thinking Color Glow Overlay */}
      {isLoading && (
        <div
          aria-hidden="true"
          className="thinking-edge-glow fixed inset-0 z-20 pointer-events-none"
        />
      )}

      {/* Drawer Backdrop (All screen sizes when open) */}
      {drawerOpen && (
        <div
          onClick={() => setDrawerOpen(false)}
          className="fixed inset-0 z-30 bg-black/30 backdrop-blur-[2px]"
        />
      )}

      {/* Slide-over Drawer (Works on both Mobile & Laptop/Desktop) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r transition-transform duration-300 ${
          drawerOpen ? "translate-x-0" : "-translate-x-full"
        }`}
        style={{
          background: "var(--bg-surface-low)",
          borderColor: "var(--border-subtle)",
          paddingTop: "env(safe-area-inset-top)",
          paddingBottom: "env(safe-area-inset-bottom)",
        }}
      >
        <div className="flex items-center justify-between px-4 py-4">
          <div className="flex items-center gap-2.5">
            <div
              className="flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-sm"
              style={{
                background: "linear-gradient(135deg, #005139 0%, #106b4e 100%)",
              }}
            >
              <PalmLeafIcon className="h-5 w-5" />
            </div>
            <div>
              <div className="text-base font-semibold tracking-tight">SiddhaGPT</div>
              <div className="text-[11px]" style={{ color: "var(--text-muted)" }}>
                Herbal Intelligence
              </div>
            </div>
          </div>
          <button
            onClick={() => setDrawerOpen(false)}
            className="flex h-10 w-10 items-center justify-center rounded-full hover:bg-black/5"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" style={{ color: "var(--text-secondary)" }} />
          </button>
        </div>

        <div className="px-3">
          <button
            onClick={startNewChat}
            className="flex w-full items-center gap-2.5 rounded-2xl px-4 py-3 text-sm font-medium transition-all active:scale-[0.98]"
            style={{
              background: "var(--bg-surface)",
              border: "1px solid var(--border-subtle)",
              color: "var(--text-primary)",
            }}
          >
            <Plus className="h-4 w-4" style={{ color: "var(--primary)" }} />
            New Chat
          </button>
        </div>

        <div className="mt-3 px-3">
          <button
            onClick={() => setDarkMode((d) => !d)}
            className="flex w-full items-center justify-between rounded-2xl px-4 py-2.5 text-xs font-medium transition-colors hover:bg-black/5"
            style={{ color: "var(--text-secondary)" }}
          >
            <span>{darkMode ? "Light Mode" : "Dark Mode"}</span>
            {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>

        {/* Account Section */}
        <div className="mt-auto border-t px-3 py-3" style={{ borderColor: "var(--border-subtle)" }}>
          {userEmail ? (
            <div className="flex items-center justify-between rounded-2xl px-3 py-2.5" style={{ background: "var(--bg-surface)" }}>
              <div className="flex items-center gap-2.5 min-w-0">
                <div
                  className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white"
                  style={{ background: "var(--primary)" }}
                >
                  <User className="h-4 w-4" />
                </div>
                <span className="truncate text-xs font-medium">{userEmail}</span>
              </div>
              <button
                onClick={() => setUserEmail(null)}
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full hover:bg-black/5"
                aria-label="Sign out"
              >
                <LogOut className="h-4 w-4" style={{ color: "var(--text-secondary)" }} />
              </button>
            </div>
          ) : (
            <button
              onClick={() => {
                setDrawerOpen(false);
                setAuthOpen(true);
              }}
              className="flex w-full items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-xs font-semibold text-white transition-all active:scale-[0.98]"
              style={{ background: "var(--primary)" }}
            >
              <LogIn className="h-4 w-4" />
              Sign In / Sign Up
            </button>
          )}
          <p className="mt-3 px-1 text-[11px] leading-relaxed" style={{ color: "var(--text-muted)" }}>
            Educational support for BSMS students. Not for individualized diagnosis.
          </p>
        </div>
      </aside>

      {/* Main Chat Area */}
      <main className="relative flex min-w-0 flex-1 flex-col">
        {isWelcome && (
          <div
            aria-hidden="true"
            className="espresso-orb fixed left-1/2 top-1/3 w-96 h-96 rounded-full blur-3xl pointer-events-none"
            style={{
              background:
                "radial-gradient(circle at 40% 40%, rgba(246, 237, 224, 0.88), rgba(168, 118, 72, 0.55) 50%, rgba(69, 39, 21, 0.45) 85%)",
            }}
          />
        )}

        {/* Top Bar (3-line Hamburger visible on BOTH Laptop & Mobile) */}
        <header
          className="relative z-10 flex items-center justify-between px-3 py-2.5 md:px-6"
          style={{ paddingTop: "max(0.625rem, env(safe-area-inset-top))" }}
        >
          <div className="flex items-center gap-2">
            <button
              onClick={() => setDrawerOpen(true)}
              className="flex h-11 w-11 items-center justify-center rounded-full transition-colors hover:bg-black/5"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-base font-semibold tracking-tight">
              SiddhaGPT
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setDarkMode((d) => !d)}
              className="flex h-10 w-10 items-center justify-center rounded-full transition-colors hover:bg-black/5"
              aria-label="Toggle theme"
              style={{ color: "var(--text-secondary)" }}
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              onClick={() => setAuthOpen(true)}
              className="flex h-9 items-center gap-1.5 rounded-full px-3 text-xs font-medium transition-colors hover:bg-black/5"
              style={{
                border: "1px solid var(--border-subtle)",
                color: "var(--text-primary)",
              }}
            >
              <User className="h-3.5 w-3.5" />
              <span>{userEmail ? "Account" : "Sign In"}</span>
            </button>
            <button
              onClick={startNewChat}
              className="flex h-10 items-center gap-1.5 rounded-full px-3 text-xs font-medium transition-colors hover:bg-black/5"
              style={{ color: "var(--text-secondary)" }}
            >
              <Plus className="h-4 w-4" />
              <span className="hidden sm:inline">New</span>
            </button>
          </div>
        </header>

        {/* Scrollable Conversation */}
        <div
          ref={scrollRef}
          onScroll={handleScroll}
          className="relative z-10 flex-1 overflow-y-auto px-4 pb-36 pt-2 md:px-8"
        >
          <div className="mx-auto max-w-3xl">
            {isWelcome ? (
              <div className="msg-enter flex flex-col items-center pt-6 text-center md:pt-12">
                <div
                  className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl text-white shadow-md"
                  style={{
                    background: "linear-gradient(135deg, #005139 0%, #d4942a 140%)",
                  }}
                >
                  <PalmLeafIcon className="h-8 w-8" />
                </div>

                {/* Bilingual Hero: Kavivanar for Tamil, Ringbearer/Cinzel for English */}
                <h1
                  className="text-[28px] leading-snug md:text-[36px]"
                  style={{ fontFamily: "var(--font-kavivanar), sans-serif" }}
                >
                  வணக்கம், சித்த மருத்துவ மாணவரே
                </h1>
                <h2
                  className="mt-1 text-[20px] font-semibold tracking-wide md:text-[26px]"
                  style={{
                    fontFamily: "'Ringbearer', var(--font-ringbearer), serif",
                    color: "var(--primary)",
                  }}
                >
                  SiddhaGPT — Herbal Intelligence
                </h2>
                <p
                  className="mt-2.5 max-w-md text-[14px] leading-relaxed md:text-[15px]"
                  style={{ color: "var(--text-secondary)" }}
                >
                  Ask naturally in <strong>Tamil</strong>, <strong>English</strong>,{" "}
                  <strong>Tamil + English</strong>, or <strong>Tanglish</strong>.
                </p>

                <div className="mt-8 grid w-full grid-cols-1 gap-3 sm:grid-cols-2">
                  {SUGGESTIONS.map((item) => (
                    <button
                      key={item.title}
                      onClick={() => void sendMessage(item.prompt)}
                      className="group flex flex-col items-start rounded-2xl p-4 text-left transition-all duration-200 hover:-translate-y-0.5 active:scale-[0.98]"
                      style={{
                        background: "var(--bg-surface)",
                        border: "1px solid var(--border-subtle)",
                        boxShadow: "0 2px 10px rgba(0,0,0,0.03)",
                      }}
                    >
                      <span className="text-sm font-semibold" style={{ color: "var(--text-primary)" }}>
                        {item.title}
                      </span>
                      <span className="mt-1 text-xs" style={{ color: "var(--text-secondary)" }}>
                        {item.subtitle}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="flex flex-col gap-6 py-4">
                {messages.map((msg, idx) =>
                  msg.role === "user" ? (
                    <div key={msg.id} className="msg-enter flex justify-end">
                      <div
                        className="max-w-[85%] rounded-3xl px-4 py-3 text-[15px] leading-relaxed md:max-w-[75%]"
                        style={{
                          background: "var(--bg-user-bubble)",
                          color: "var(--text-primary)",
                        }}
                      >
                        {msg.content}
                      </div>
                    </div>
                  ) : (
                    <div key={msg.id} className="msg-enter flex items-start gap-3">
                      <div
                        className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-white"
                        style={{
                          background: "linear-gradient(135deg, #005139 0%, #106b4e 100%)",
                        }}
                      >
                        <PalmLeafIcon className="h-4 w-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        {msg.grounded && (
                          <div
                            className="mb-2 inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium"
                            style={{
                              background: "var(--secondary-container)",
                              color: "var(--on-secondary-container)",
                            }}
                          >
                            <BookOpen className="h-3 w-3" />
                            Verified Textbook Grounding
                          </div>
                        )}
                        <div className="whitespace-pre-wrap text-[15px] leading-[1.65]">
                          {msg.content}
                        </div>
                        <div className="mt-2.5 flex items-center gap-2">
                          <button
                            onClick={() => void handleCopy(msg.id, msg.content)}
                            className="flex h-8 items-center gap-1.5 rounded-full px-2.5 text-xs transition-colors hover:bg-black/5"
                            style={{ color: "var(--text-secondary)" }}
                          >
                            {copiedId === msg.id ? (
                              <>
                                <Check className="h-3.5 w-3.5" style={{ color: "var(--primary)" }} />
                                Copied
                              </>
                            ) : (
                              <>
                                <Copy className="h-3.5 w-3.5" />
                                Copy
                              </>
                            )}
                          </button>
                          {idx === messages.length - 1 && !isLoading && (
                            <button
                              onClick={handleRegenerate}
                              className="flex h-8 items-center gap-1.5 rounded-full px-2.5 text-xs transition-colors hover:bg-black/5"
                              style={{ color: "var(--text-secondary)" }}
                            >
                              <RotateCcw className="h-3.5 w-3.5" />
                              Regenerate
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  ),
                )}

                {isLoading && (
                  <div className="msg-enter flex items-start gap-3">
                    <div
                      className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-white"
                      style={{
                        background: "linear-gradient(135deg, #005139 0%, #d4942a 140%)",
                      }}
                    >
                      <PalmLeafIcon className="h-4 w-4 animate-pulse" />
                    </div>
                    <div className="flex flex-1 flex-col gap-2.5 pt-2">
                      <div className="thinking-wave w-3/4" />
                      <div className="thinking-wave w-1/2" />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Scroll to Bottom Pill */}
        {showScrollBtn && (
          <button
            onClick={() => scrollToBottom(true)}
            className="fixed bottom-28 left-1/2 z-20 flex h-10 w-10 -translate-x-1/2 items-center justify-center rounded-full shadow-md transition-transform active:scale-95"
            style={{
              background: "var(--bg-surface)",
              border: "1px solid var(--border-subtle)",
              color: "var(--text-primary)",
            }}
            aria-label="Scroll to bottom"
          >
            <ArrowDown className="h-4 w-4" />
          </button>
        )}

        {/* Floating Pill Input Bar (Transparent backdrop on welcome so espresso wave shows behind!) */}
        <div
          className="pointer-events-none fixed inset-x-0 bottom-0 z-20 px-3 pb-3 pt-6 md:px-8 md:pb-5"
          style={{
            background: isWelcome
              ? "transparent"
              : "linear-gradient(to top, var(--bg-canvas) 65%, transparent)",
            paddingBottom: "max(0.75rem, env(safe-area-inset-bottom))",
          }}
        >
          <div className="pointer-events-auto mx-auto max-w-3xl">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void sendMessage();
              }}
              className="input-pill-glow flex items-end gap-2 rounded-[28px] px-4 py-2 transition-shadow duration-200"
              style={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-subtle)",
                boxShadow: "var(--shadow-pill)",
              }}
            >
              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={(e) => {
                  setInput(e.target.value);
                  adjustTextarea();
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void sendMessage();
                  }
                }}
                placeholder="Ask in Tamil, English, or Tanglish..."
                className="max-h-36 flex-1 resize-none bg-transparent py-2.5 text-[15px] leading-snug outline-none"
                style={{ color: "var(--text-primary)" }}
              />
              <button
                type="submit"
                disabled={!input.trim() || isLoading}
                className="mb-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white transition-all active:scale-90 disabled:opacity-35"
                style={{ background: "var(--primary)" }}
                aria-label="Send message"
              >
                <ArrowUp className="h-5 w-5" />
              </button>
            </form>
          </div>
        </div>
      </main>

      {/* Account Sign In / Sign Up Modal */}
      {authOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs">
          <div
            className="w-full max-w-sm rounded-3xl p-6 shadow-2xl"
            style={{
              background: "var(--bg-surface)",
              border: "1px solid var(--border-subtle)",
            }}
          >
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">
                {authMode === "signin" ? "Sign In to SiddhaGPT" : "Create Account"}
              </h3>
              <button
                onClick={() => setAuthOpen(false)}
                className="flex h-8 w-8 items-center justify-center rounded-full hover:bg-black/5"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <button
              type="button"
              onClick={handleGoogleAuth}
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl py-2.5 text-sm font-medium transition-colors hover:bg-black/5"
              style={{
                border: "1px solid var(--border-subtle)",
                color: "var(--text-primary)",
              }}
            >
              <span>Continue with Google</span>
            </button>

            <div className="my-4 flex items-center gap-3 text-xs" style={{ color: "var(--text-muted)" }}>
              <div className="h-px flex-1" style={{ background: "var(--border-subtle)" }} />
              <span>or with email</span>
              <div className="h-px flex-1" style={{ background: "var(--border-subtle)" }} />
            </div>

            <form onSubmit={handleEmailAuth} className="flex flex-col gap-3">
              <input
                type="email"
                required
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
                placeholder="Email address"
                className="rounded-2xl px-4 py-2.5 text-sm outline-none"
                style={{
                  background: "var(--bg-surface-low)",
                  border: "1px solid var(--border-subtle)",
                  color: "var(--text-primary)",
                }}
              />
              <input
                type="password"
                required
                value={authPassword}
                onChange={(e) => setAuthPassword(e.target.value)}
                placeholder="Password"
                className="rounded-2xl px-4 py-2.5 text-sm outline-none"
                style={{
                  background: "var(--bg-surface-low)",
                  border: "1px solid var(--border-subtle)",
                  color: "var(--text-primary)",
                }}
              />
              <button
                type="submit"
                className="mt-1 rounded-2xl py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
                style={{ background: "var(--primary)" }}
              >
                {authMode === "signin" ? "Sign In" : "Sign Up"}
              </button>
            </form>

            <p className="mt-4 text-center text-xs" style={{ color: "var(--text-secondary)" }}>
              {authMode === "signin" ? "New to SiddhaGPT? " : "Already have an account? "}
              <button
                type="button"
                onClick={() => setAuthMode(authMode === "signin" ? "signup" : "signin")}
                className="font-semibold underline"
                style={{ color: "var(--primary)" }}
              >
                {authMode === "signin" ? "Sign Up" : "Sign In"}
              </button>
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export default ChatShell;
