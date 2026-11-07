import type { ReleaseCommand } from "../../contract-guildery/releases";

// Le réordonnancement des releases planifiées, en direct : la nouvelle file complète (la passerelle exige une permutation exacte des
// planifiées qu'elle connaît, sinon « la file a changé »). Pur : renvoie la liste à envoyer, ou null quand rien ne change.
export function movedIds(ids: string[], id: string, delta: -1 | 1): string[] | null {
  const i = ids.indexOf(id), j = i + delta;
  if (i < 0 || j < 0 || j >= ids.length) return null;
  const out = [...ids];
  [out[i], out[j]] = [out[j]!, out[i]!];
  return out;
}
export function droppedIds(ids: string[], dragId: string, overId: string): string[] | null {
  const a = ids.indexOf(dragId), b = ids.indexOf(overId);
  if (a < 0 || b < 0 || a === b) return null;
  const out = [...ids];
  out.splice(b, 0, out.splice(a, 1)[0]!);
  return out;
}

export const PLAN_TITLE_MAX = 200;
export type PlanForm = { type: "patch" | "minor" | "major"; title: string; direction: string };
// Le formulaire d'ajout -> la commande, ou le champ à corriger.
export function planAddCommand(f: PlanForm): { command: Extract<ReleaseCommand, { kind: "release-plan-add" }> } | { field: "title" | "direction" } {
  const title = f.title.trim(), direction = f.direction.trim();
  if (!title || title.length > PLAN_TITLE_MAX || /[\r\n]/.test(title)) return { field: "title" };
  if (direction.length > PLAN_TITLE_MAX || /[\r\n]/.test(direction)) return { field: "direction" };
  return { command: { kind: "release-plan-add", type: f.type, title, ...direction ? { direction } : {} } };
}
