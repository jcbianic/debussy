import type { Schemas } from "~/utils/gateway.gen";
import { lineDiff } from "./assignments.ts";

export type Instructions = Schemas["Instructions"];
export type InstructionsCommit = Instructions["commit"];

const MARK = { same: " ", del: "-", add: "+" } as const;

export const agentDiffLines = (from: string, to: string): string[] => lineDiff(from, to).map((l) => `${MARK[l.kind]}${l.text}`);
