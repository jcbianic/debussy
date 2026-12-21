import { tk, type MessageKey } from "./i18n.ts";

export interface Provider { id: string; name: string; logo: string }

const provider = (id: string, name: string): Provider => ({ id, name, logo: `/providers/${id}.svg` });

export const CLAUDE = provider("claude", "Claude");

const PREFIXES: [RegExp, Provider][] = [
  [/^(claude|opus|sonnet|haiku|fable)/i, CLAUDE],
  [/^(gpt|chatgpt|o\d|codex)/i, provider("openai", "ChatGPT")],
  [/^(mistral|mixtral|codestral|magistral|ministral)/i, provider("mistral", "Mistral")],
  [/^gemini/i, provider("gemini", "Gemini")],
];

export const providerOf = (model?: string | null): Provider => PREFIXES.find(([re]) => re.test((model ?? "").trim()))?.[1] ?? CLAUDE;

export const harnessShown = (harness?: string | null): { label: MessageKey; logo: string } =>
  harness === "vibe"
    ? { label: tk("shell.harness.vibe"), logo: "/providers/mistral.svg" }
    : { label: tk("shell.harness.claude"), logo: "/providers/claude.svg" };
