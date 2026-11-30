// The Director's edit of an agent's instructions, without Vue or Nuxt: the gateway's shape and the diff between two texts.
import type { Schemas } from "~/utils/gateway.gen";
import { lineDiff } from "./assignments.ts";

export type Instructions = Schemas["Instructions"];
export type InstructionsCommit = Instructions["commit"];

const MARK = { same: " ", del: "-", add: "+" } as const;

/** The lines two texts do not share, as a diff the Diff component tints: ` ` kept, `-` only in `from`, `+` only in `to` (`lineDiff`, said as a patch says it). */
export const agentDiffLines = (from: string, to: string): string[] => lineDiff(from, to).map((l) => `${MARK[l.kind]}${l.text}`);
