import type { Tongue } from "./format.ts";
import { postSaid } from "./post.ts";

/** What a mission is made of, as its view gives it: who it is for, the thread it holds there and what that is called, its title at birth, its agent. */
export interface Mission { owner: string; owner_name: string; thread: string; thread_name: string; title: string; role_name: string; name: string }

/** What a mission is, in the reader's language: a post by what it holds and where (« Garde l'état « Atterrissage » · Boutique »), a card's own
 * mission « Handler » (its card is said beside it), else what whoever gave it wrote, else its agent. The titles of the ledger stay as they were born. */
export function missionSaid(m: Mission, tongue: Tongue): string {
  const { t } = tongue;
  if (m.thread.startsWith("stage:") && m.thread_name) return `${postSaid({ function: "stage-steward", post: m.thread_name }, tongue)} · ${m.owner_name}`;
  if (m.owner.startsWith("card:") && !m.thread) return t("shell.owner.handler");
  return m.title || m.role_name || m.name;
}
