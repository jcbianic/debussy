// PROTOTYPE (throwaway): what the variants of the conversation (`?variant=` on a session's page) share. A run's steps interleaved as
// they happened (from the trace's `order`), the tools that follow one another grouped, and a small markdown renderer for the answers
// (headings, lists, code, tables, quotes, emphasis, links). Not tested: it lives only on the prototype branch.
import type { ChatRun } from "./chat.ts";
import type { ToolView } from "./sessions.ts";

export const PROTO_CHAT_VARIANTS = [
  { key: "actuel", name: "Actuel" },
  { key: "A", name: "Lecture" },
  { key: "B", name: "Fiche" },
  { key: "C", name: "Journal" },
  { key: "D", name: "Marge" },
] as const;

export type ProtoStep = { kind: "say"; text: string } | { kind: "tools"; tools: ToolView[] };

/** A run's steps in the order they happened, the tools that follow one another in one step. Without `order`, the words then the tools. */
export function protoChatSteps(run: ChatRun): ProtoStep[] {
  const order = run.order || "s".repeat(run.says.length) + "t".repeat(run.tools.length);
  const steps: ProtoStep[] = [];
  let s = 0;
  let t = 0;
  for (const c of order) {
    if (c === "s" && run.says[s] !== undefined) steps.push({ kind: "say", text: run.says[s++]! });
    else if (c === "t" && run.tools[t]) {
      const last = steps[steps.length - 1];
      if (last?.kind === "tools") last.tools.push(run.tools[t++]!);
      else steps.push({ kind: "tools", tools: [run.tools[t++]!] });
    }
  }
  return steps;
}

/** « 2 messages · 7 outils · 1 échec »: what a run did, counted. */
export function protoChatWork(run: ChatRun): string {
  const failed = run.tools.filter((t) => !t.ok).length;
  const parts = [];
  if (run.says.length) parts.push(`${run.says.length} message${run.says.length > 1 ? "s" : ""}`);
  if (run.tools.length) parts.push(`${run.tools.length} outil${run.tools.length > 1 ? "s" : ""}`);
  if (failed) parts.push(`${failed} échec${failed > 1 ? "s" : ""}`);
  return parts.join(" · ");
}

/** A tool's argument on one line, its path shortened to its last two parts. */
export function protoChatArg(t: ToolView): string {
  const line = (t.arg || "").split("\n")[0] ?? "";
  return /^[\w./-]+\/[\w.-]+$/.test(line) ? line.split("/").slice(-2).join("/") : line;
}

export const protoChatTool = (name: string) => (name.startsWith("mcp__") ? name.split("__").slice(1).join(" · ") : name);

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function inline(s: string): string {
  const codes: string[] = [];
  let out = escape(s).replace(/`([^`]+)`/g, (_, c: string) => `\uE000${codes.push(c) - 1}\uE000`);
  out = out
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  return out.replace(/\uE000(\d+)\uE000/g, (_, i: string) => `<code>${codes[Number(i)]}</code>`);
}

const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));

/** Markdown to HTML, the text escaped first: what an agent's answer usually holds, nothing more. */
export function protoChatMarkdown(text: string): string {
  const lines = text.replace(/\r/g, "").split("\n");
  const html: string[] = [];
  let para: string[] = [];
  const flush = () => { if (para.length) { html.push(`<p>${inline(para.join(" "))}</p>`); para = []; } };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]!;
    if (line.startsWith("```")) {
      flush();
      const code: string[] = [];
      while (++i < lines.length && !lines[i]!.startsWith("```")) code.push(lines[i]!);
      html.push(`<pre><code>${escape(code.join("\n"))}</code></pre>`);
    } else if (/^#{1,4} /.test(line)) {
      flush();
      const level = Math.min(4, line.indexOf(" ") + 1);
      html.push(`<h${level}>${inline(line.replace(/^#+ /, ""))}</h${level}>`);
    } else if (/^\s*([-*]|\d+\.) /.test(line)) {
      flush();
      const ordered = /^\s*\d+\./.test(line);
      const items: string[] = [];
      while (i < lines.length && /^\s*([-*]|\d+\.) /.test(lines[i]!)) items.push(`<li>${inline(lines[i++]!.replace(/^\s*([-*]|\d+\.) /, ""))}</li>`);
      i--;
      html.push(ordered ? `<ol>${items.join("")}</ol>` : `<ul>${items.join("")}</ul>`);
    } else if (line.startsWith(">")) {
      flush();
      const quote: string[] = [];
      while (i < lines.length && lines[i]!.startsWith(">")) quote.push(lines[i++]!.replace(/^>\s?/, ""));
      i--;
      html.push(`<blockquote>${inline(quote.join(" "))}</blockquote>`);
    } else if (line.trim().startsWith("|") && /^\s*\|?[\s:-]+\|/.test(lines[i + 1] ?? "")) {
      flush();
      const head = cells(line);
      i++;
      const rows: string[][] = [];
      while (i + 1 < lines.length && lines[i + 1]!.trim().startsWith("|")) rows.push(cells(lines[++i]!));
      html.push(`<table><thead><tr>${head.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
    } else if (!line.trim()) flush();
    else para.push(line.trim());
  }
  flush();
  return html.join("");
}
