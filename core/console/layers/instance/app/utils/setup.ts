// The setup region's words, with no Vue or Nuxt (ADR 0117): which icon and label each of the seven steps wears, what the next one asks
// of the Director, and the name of the steward who proposes. Which step is done, which is next, whether the region shows: the domain's
// (GET /instance/setup); here only what a person reads and where an act leads.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { InstanceSetup, InstanceSetupStep } from "./instance";

/** The command that does steps 2 and 3 again after a refusal or a network failure: copied, never run by the console. */
export const SETUP_EQUIP = "debussy instance setup --equip";

const STEPS: Record<string, { icon: string; label: MessageKey; short: MessageKey }> = {
  product: { icon: "i-lucide-package", label: tk("instance.setup.step.product"), short: tk("instance.setup.short.product") },
  library: { icon: "i-lucide-plug", label: tk("instance.setup.step.library"), short: tk("instance.setup.short.library") },
  steward: { icon: "i-lucide-bot", label: tk("instance.setup.step.steward"), short: tk("instance.setup.short.steward") },
  proposal: { icon: "i-lucide-sparkles", label: tk("instance.setup.step.proposal"), short: tk("instance.setup.short.proposal") },
  board: { icon: "i-lucide-kanban", label: tk("instance.setup.step.board"), short: tk("instance.setup.short.board") },
  agents: { icon: "i-lucide-users", label: tk("instance.setup.step.agents"), short: tk("instance.setup.short.agents") },
  card: { icon: "i-lucide-square-plus", label: tk("instance.setup.step.card"), short: tk("instance.setup.short.card") },
};

/** One step as the region draws it: its number, `state` (done, the next, or still to come), its words and the proof when done. */
export interface SetupRow { id: string; n: number; state: "done" | "next" | "todo"; icon: string; label: string; short: string; proof: string }

export function setupRows(setup: InstanceSetup, { label }: Tongue): SetupRow[] {
  return setup.steps.map((s, i) => {
    const words = STEPS[s.id]!;
    return { id: s.id, n: i + 1, state: s.done ? "done" : s.id === setup.next ? "next" : "todo", icon: s.done ? "i-lucide-check" : words.icon, label: label(words.label), short: label(words.short), proof: s.done ? s.detail : "" };
  });
}

/** What the next step asks: `equip` (steps 2 and 3: a command to copy), `propose` (the proposal: the button that opens the composer), `board` and `agents` (drawn from the Library), `card` (a first card), or nothing. */
export type SetupAct = "equip" | "propose" | "board" | "agents" | "card" | "";

export function setupAct(setup: InstanceSetup): SetupAct {
  switch (setup.next) {
    case "library": case "steward": return "equip";
    case "proposal": return "propose";
    case "board": case "agents": case "card": return setup.next;
    default: return "";
  }
}

const step = (setup: InstanceSetup, id: string): InstanceSetupStep | undefined => setup.steps.find((s) => s.id === id);

/** The steward's name for the invitation: its persona once drawn, else "". */
export const setupSteward = (setup: InstanceSetup): string => step(setup, "steward")?.detail ?? "";

/** The Product the proposal is about. */
export const setupProduct = (setup: InstanceSetup): string => step(setup, "product")?.detail ?? "";

/** The session of the proposal once it was asked: where « Reprendre la conversation » leads ("" before). */
export const setupSession = (setup: InstanceSetup): string => { const p = step(setup, "proposal"); return p?.done ? p.session : ""; };
