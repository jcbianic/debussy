// The Director's edit of an agent's instructions, without Vue or Nuxt: the gateway's shape and the diff between two texts.
import type { Schemas } from "~/utils/gateway.gen";

export type Instructions = Schemas["Instructions"];
export type InstructionsCommit = Instructions["commit"];

const split = (text: string) => (text === "" ? [] : text.split("\n"));

/** The lines two texts do not share, as a diff the Diff component tints: ` ` kept, `-` only in `from`, `+` only in `to` (a longest common subsequence). */
export function lineDiff(from: string, to: string): string[] {
  const a = split(from), b = split(to);
  const keep = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) keep[i]![j] = a[i] === b[j] ? keep[i + 1]![j + 1]! + 1 : Math.max(keep[i + 1]![j]!, keep[i]![j + 1]!);
  const out: string[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push(` ${a[i]}`); i++; j++; }
    else if (i < a.length && (j === b.length || keep[i + 1]![j]! >= keep[i]![j + 1]!)) out.push(`-${a[i++]}`);
    else out.push(`+${b[j++]}`);
  }
  return out;
}
