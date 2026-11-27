import { tk, type MessageKey } from "./i18n.ts";

// Who is behind a conversation when no agent is: the provider of the model, by its name, drawn by its logo. Debussy runs Claude Code
// sessions only today, so Claude is the answer wherever the model is not known; the table is ready for the others.
export interface Provider { id: string; name: string; logo: string }

const provider = (id: string, name: string): Provider => ({ id, name, logo: `/providers/${id}.svg` });

export const CLAUDE = provider("claude", "Claude");

// A model's name starts with its provider's mark: first match wins.
const PREFIXES: [RegExp, Provider][] = [
  [/^(claude|opus|sonnet|haiku|fable)/i, CLAUDE],
  [/^(gpt|chatgpt|o\d|codex)/i, provider("openai", "ChatGPT")],
  [/^(mistral|mixtral|codestral|magistral|ministral)/i, provider("mistral", "Mistral")],
  [/^gemini/i, provider("gemini", "Gemini")],
];

/** The provider of a model (« claude-opus-5-5 », « gpt-5 »…); Claude when the model is empty or unknown. */
export const providerOf = (model?: string | null): Provider => PREFIXES.find(([re]) => re.test((model ?? "").trim()))?.[1] ?? CLAUDE;

/** The harness an agent or a session runs on, as a person reads it: its label (a key, `useLabel` says it) and its logo. Absent: Claude Code. */
export const harnessShown = (harness?: string | null): { label: MessageKey; logo: string } =>
  harness === "vibe"
    ? { label: tk("shell.harness.vibe"), logo: "/providers/mistral.svg" }
    : { label: tk("shell.harness.claude"), logo: "/providers/claude.svg" };
