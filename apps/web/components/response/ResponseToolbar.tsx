"use client";

import {
  Bookmark,
  Check,
  Copy,
  FileText,
  Languages,
  RotateCcw,
  Share2,
  Sparkles,
} from "lucide-react";

interface ResponseToolbarProps {
  copied: boolean;
  saved: boolean;
  isLast: boolean;
  isLoading: boolean;
  onCopy: () => void;
  onSave: () => void;
  onRegenerate: () => void;
  onTransform: (instruction: string) => void;
  onShare: () => void;
}

export function ResponseToolbar({
  copied,
  saved,
  isLast,
  isLoading,
  onCopy,
  onSave,
  onRegenerate,
  onTransform,
  onShare,
}: ResponseToolbarProps) {
  const btnClass =
    "inline-flex h-8 items-center gap-1.5 rounded-full px-2.5 text-xs transition-colors hover:bg-black/5 disabled:opacity-40";

  return (
    <div
      className="mt-3 flex flex-wrap items-center gap-1 border-t pt-2.5"
      style={{ borderColor: "var(--border-subtle)", color: "var(--text-secondary)" }}
    >
      <button type="button" onClick={onCopy} className={btnClass} title="Copy answer">
        {copied ? (
          <>
            <Check className="h-3.5 w-3.5" style={{ color: "var(--primary)" }} />
            <span>Copied</span>
          </>
        ) : (
          <>
            <Copy className="h-3.5 w-3.5" />
            <span>Copy</span>
          </>
        )}
      </button>

      <button type="button" onClick={onSave} className={btnClass} title="Save answer">
        <Bookmark
          className="h-3.5 w-3.5"
          style={saved ? { color: "var(--primary)", fill: "var(--primary)" } : undefined}
        />
        <span>{saved ? "Saved" : "Save"}</span>
      </button>

      {isLast && (
        <button
          type="button"
          disabled={isLoading}
          onClick={onRegenerate}
          className={btnClass}
          title="Regenerate answer"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Regenerate</span>
        </button>
      )}

      <button
        type="button"
        disabled={isLoading}
        onClick={() => onTransform("Simplify the previous explanation into easy bullet points.")}
        className={btnClass}
        title="Simplify explanation"
      >
        <Sparkles className="h-3.5 w-3.5" />
        <span>Simplify</span>
      </button>

      <button
        type="button"
        disabled={isLoading}
        onClick={() => onTransform("Translate the previous answer into clear Tamil with English medical terms in parentheses.")}
        className={btnClass}
        title="Translate to Tamil"
      >
        <Languages className="h-3.5 w-3.5" />
        <span>Translate</span>
      </button>

      <button
        type="button"
        disabled={isLoading}
        onClick={() => onTransform("Convert the previous answer into structured BSMS 10-mark exam notes.")}
        className={btnClass}
        title="Convert to exam notes"
      >
        <FileText className="h-3.5 w-3.5" />
        <span>Exam Notes</span>
      </button>

      <button type="button" onClick={onShare} className={btnClass} title="Share answer">
        <Share2 className="h-3.5 w-3.5" />
        <span>Share</span>
      </button>
    </div>
  );
}
