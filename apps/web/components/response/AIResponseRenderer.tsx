"use client";

import React from "react";
import { BookOpen, GitBranch } from "lucide-react";

export interface SourceCitation {
  title?: string;
  volume?: string;
  chapter?: string;
  page?: string | number;
  reference?: string;
}

interface AIResponseRendererProps {
  content: string;
  mode?: "siddha" | "modern" | "integrated";
  grounded?: boolean;
  sources?: SourceCitation[];
}

function renderInline(text: string): React.ReactNode[] {
  // Safe inline parser for **bold**, *italic*, and `code` without dangerouslySetInnerHTML
  const tokens = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return (
        <strong key={idx} className="font-semibold" style={{ color: "var(--text-primary)" }}>
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("*") && token.endsWith("*") && token.length > 2) {
      return (
        <em key={idx} className="italic">
          {token.slice(1, -1)}
        </em>
      );
    }
    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      return (
        <code
          key={idx}
          className="rounded px-1.5 py-0.5 text-[13px]"
          style={{
            background: "var(--bg-surface-container)",
            color: "var(--primary)",
          }}
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{token}</React.Fragment>;
  });
}

function AcademicTable({ lines }: { lines: string[] }) {
  const parseRow = (row: string) =>
    row
      .trim()
      .replace(/^\|/, "")
      .replace(/\|$/, "")
      .split("|")
      .map((cell) => cell.trim());

  const headers = parseRow(lines[0]);
  const bodyRows = lines.slice(2).map(parseRow);

  return (
    <div
      className="my-4 w-full overflow-x-auto rounded-xl border"
      style={{
        borderColor: "var(--border-subtle)",
        background: "var(--bg-surface)",
      }}
    >
      <table className="w-full min-w-[420px] border-collapse text-left text-[14px]">
        <thead>
          <tr
            className="border-b"
            style={{
              background: "var(--bg-surface-low)",
              borderColor: "var(--border-subtle)",
            }}
          >
            {headers.map((h, i) => (
              <th
                key={i}
                className="px-3.5 py-2.5 font-semibold"
                style={{ color: "var(--primary)" }}
              >
                {renderInline(h)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {bodyRows.map((row, rIdx) => (
            <tr
              key={rIdx}
              className="border-b last:border-b-0"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              {row.map((cell, cIdx) => (
                <td
                  key={cIdx}
                  className="px-3.5 py-2.5 align-top leading-relaxed"
                  style={{ color: "var(--text-primary)" }}
                >
                  {renderInline(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function FlowchartRenderer({ code }: { code: string }) {
  return (
    <div
      className="my-4 rounded-xl border p-4"
      style={{
        borderColor: "var(--border-subtle)",
        background: "var(--bg-surface-low)",
      }}
    >
      <div
        className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider"
        style={{ color: "var(--primary)" }}
      >
        <GitBranch className="h-3.5 w-3.5" />
        <span>Clinical / Concept Flow</span>
      </div>
      <pre
        className="overflow-x-auto whitespace-pre-wrap text-[13px] leading-relaxed"
        style={{ color: "var(--text-secondary)" }}
      >
        {code.trim()}
      </pre>
    </div>
  );
}

export function AIResponseRenderer({
  content,
  mode,
  grounded,
  sources,
}: AIResponseRendererProps) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;

  // Optional AnswerHeader if first non-empty line is a markdown heading
  while (i < lines.length && !lines[i].trim()) i++;
  if (i < lines.length && /^#{1,2}\s+/.test(lines[i])) {
    const title = lines[i].replace(/^#{1,2}\s+/, "").trim();
    i++;
    blocks.push(
      <div
        key="answer-header"
        className="mb-4 border-b pb-3"
        style={{ borderColor: "var(--border-subtle)" }}
      >
        <div className="mb-1.5 flex flex-wrap items-center gap-2">
          {mode && (
            <span
              className="rounded-full px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wide"
              style={{
                background: "var(--bg-surface-container)",
                color: "var(--primary)",
              }}
            >
              {mode === "siddha"
                ? "Siddha"
                : mode === "modern"
                  ? "Modern Medicine"
                  : "Integrated"}
            </span>
          )}
          {grounded && (
            <span
              className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium"
              style={{
                background: "var(--secondary-container)",
                color: "var(--on-secondary-container)",
              }}
            >
              <BookOpen className="h-3 w-3" />
              Textbook Grounded
            </span>
          )}
        </div>
        <h2
          className="text-[19px] font-semibold leading-snug tracking-tight md:text-[21px]"
          style={{ color: "var(--primary)" }}
        >
          {renderInline(title)}
        </h2>
      </div>,
    );
  }

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    // Fenced code / mermaid block
    if (trimmed.startsWith("```")) {
      const lang = trimmed.slice(3).trim().toLowerCase();
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++; // skip closing ```
      if (lang === "mermaid") {
        blocks.push(<FlowchartRenderer key={`mermaid-${i}`} code={codeLines.join("\n")} />);
      } else {
        blocks.push(
          <pre
            key={`code-${i}`}
            className="my-3 overflow-x-auto rounded-xl border p-3.5 text-[13px] leading-relaxed"
            style={{
              borderColor: "var(--border-subtle)",
              background: "var(--bg-surface-low)",
              color: "var(--text-primary)",
            }}
          >
            <code>{codeLines.join("\n")}</code>
          </pre>,
        );
      }
      continue;
    }

    // Markdown table
    if (
      trimmed.startsWith("|") &&
      i + 1 < lines.length &&
      /^\|?[\s:-]+\|/.test(lines[i + 1].trim())
    ) {
      const tableLines: string[] = [lines[i], lines[i + 1]];
      i += 2;
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        tableLines.push(lines[i]);
        i++;
      }
      blocks.push(<AcademicTable key={`table-${i}`} lines={tableLines} />);
      continue;
    }

    // Subheadings (### or ##)
    if (/^#{2,4}\s+/.test(trimmed)) {
      const headingText = trimmed.replace(/^#{2,4}\s+/, "");
      blocks.push(
        <h3
          key={`h-${i}`}
          className="mt-5 mb-2 text-[16px] font-semibold leading-snug"
          style={{ color: "var(--primary)" }}
        >
          {renderInline(headingText)}
        </h3>,
      );
      i++;
      continue;
    }

    // Definition block (> quote or "Definition:" / "வரையறை:")
    if (
      trimmed.startsWith(">") ||
      /^(?:\*\*)?(?:Definition|வரையறை)(?:\*\*)?:/i.test(trimmed)
    ) {
      const defText = trimmed.replace(/^>\s?/, "");
      blocks.push(
        <div
          key={`def-${i}`}
          className="my-3 rounded-r-xl border-l-4 px-4 py-2.5 text-[15px] leading-[1.65]"
          style={{
            borderColor: "var(--primary)",
            background: "var(--bg-surface-low)",
            color: "var(--text-primary)",
          }}
        >
          {renderInline(defText)}
        </div>,
      );
      i++;
      continue;
    }

    // Unordered list
    if (/^[-*•]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*•]\s+/, ""));
        i++;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="my-2.5 list-disc space-y-1.5 pl-5 text-[15px] leading-[1.65]">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>,
      );
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i++;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="my-2.5 list-decimal space-y-1.5 pl-5 text-[15px] leading-[1.65]">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ol>,
      );
      continue;
    }

    // Standard paragraph
    blocks.push(
      <p key={`p-${i}`} className="my-2 text-[15px] leading-[1.7]">
        {renderInline(trimmed)}
      </p>,
    );
    i++;
  }

  return (
    <div className="academic-response">
      {blocks}
      {sources && sources.length > 0 && (
        <div
          className="mt-4 rounded-xl border p-3.5"
          style={{
            borderColor: "var(--border-subtle)",
            background: "var(--bg-surface-low)",
          }}
        >
          <div
            className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider"
            style={{ color: "var(--primary)" }}
          >
            <BookOpen className="h-3.5 w-3.5" />
            <span>Verified Textbook References</span>
          </div>
          <ul className="space-y-1 text-xs" style={{ color: "var(--text-secondary)" }}>
            {sources.map((src, idx) => (
              <li key={idx}>
                {src.title || src.reference || "Siddha Reference"}
                {src.volume ? ` • Vol. ${src.volume}` : ""}
                {src.chapter ? ` • Ch. ${src.chapter}` : ""}
                {src.page ? ` • p. ${src.page}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
