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

export interface SetupRow { id: string; n: number; state: "done" | "next" | "todo"; icon: string; label: string; short: string; proof: string }

export function setupRows(setup: InstanceSetup, { label }: Tongue): SetupRow[] {
  return setup.steps.map((s, i) => {
    const words = STEPS[s.id]!;
    return { id: s.id, n: i + 1, state: s.done ? "done" : s.id === setup.next ? "next" : "todo", icon: s.done ? "i-lucide-check" : words.icon, label: label(words.label), short: label(words.short), proof: s.done ? s.detail : "" };
  });
}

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

export const setupProduct = (setup: InstanceSetup): string => step(setup, "product")?.detail ?? "";

export const setupSession = (setup: InstanceSetup): string => { const p = step(setup, "proposal"); return p?.done ? p.session : ""; };
