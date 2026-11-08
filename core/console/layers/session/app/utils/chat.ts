// La conversation d'une session, sans Vue ni Nuxt : des deux lectures de la passerelle (Detail, léger et relu en continu ; Trace, ce que
// les runs ont dit et fait, relue tant qu'un run tourne) aux runs que la messagerie montre. Un run porte ce qui lui a été demandé (les
// messages qu'il a lus), ce qu'il a dit en route, ses appels d'outils et sa réponse ; les messages pas encore lus attendent à part.
// Testé par `pnpm test`.
import { isRunning, type Detail, type MessageView, type RunStatus, type RunView, type ToolView, type Trace } from "./sessions.ts";

export interface ChatRun {
  n: number; id: string; status: RunStatus; live: boolean; start: string; end: string | null; cost: number | null; turns: number | null;
  asked: MessageView[]; says: string[]; tools: ToolView[]; result: string;
}
export interface Chat { runs: ChatRun[]; queue: MessageView[]; last: ChatRun | null }

/** « Read ×3, Edit, Bash » : une série d'outils résumée par nom, dans l'ordre de première apparition. */
export function toolSummary(tools: readonly ToolView[]): string {
  const counts = new Map<string, number>();
  for (const t of tools) counts.set(t.name, (counts.get(t.name) ?? 0) + 1);
  return [...counts].map(([name, n]) => (n > 1 ? `${name} ×${n}` : name)).join(", ");
}

/** Ce qu'un run a rendu : son résultat, ou, s'il a été arrêté sans résultat, l'arrêt et sa raison. */
function outcome(r: RunView): string {
  if (r.result || r.status !== "stopped") return r.result;
  return r.stop_reason ? `arrêté : ${r.stop_reason}` : "arrêté";
}

/** La conversation : un run par run du registre (ses messages lus, ses paroles en route et ses outils tirés de la trace quand elle est là,
 * sa réponse), la file d'attente à part. */
export function buildChat(d: Detail, trace: Trace | null = null): Chat {
  const traced = new Map((trace?.runs ?? []).map((r) => [r.id, r]));
  const runs = d.runs.map((r): ChatRun => ({
    n: r.n, id: r.id, status: r.status, live: isRunning(r.status), start: r.started_at, end: r.ended_at, cost: r.cost_usd, turns: r.turns,
    asked: d.messages.filter((m) => m.run === r.id), says: traced.get(r.id)?.says ?? [], tools: traced.get(r.id)?.tools ?? [], result: outcome(r),
  }));
  return { runs, queue: d.messages.filter((m) => m.state === "pending"), last: runs[runs.length - 1] ?? null };
}

/** Le run courant d'après la position de défilement : le dernier dont le repère est passé sous le haut ; tout en bas, le dernier run. */
export function currentRun(anchors: readonly { n: number; top: number }[], scrollTop: number, atBottom: boolean, slack = 24): number {
  if (!anchors.length) return 0;
  if (atBottom) return anchors[anchors.length - 1]!.n;
  const passed = anchors.filter((a) => a.top - scrollTop <= slack);
  return (passed[passed.length - 1] ?? anchors[0]!).n;
}

/** Jusqu'à ce nombre de runs, la barre les montre à plat ; au-delà elle devient compacte (taille fixe quel que soit le volume). */
export const FLAT_MAX = 6;
export const isCompact = (count: number) => count > FLAT_MAX;

/** L'icône d'un outil de Claude Code (des noms statiques : l'outil d'icônes les trouve au build). */
const ICONS: Record<string, string> = {
  Read: "i-lucide-file-text", Grep: "i-lucide-search", Glob: "i-lucide-folder-search", Edit: "i-lucide-pencil", Write: "i-lucide-file-plus",
  Bash: "i-lucide-terminal", Skill: "i-lucide-sparkles", Agent: "i-lucide-bot", WebFetch: "i-lucide-globe", WebSearch: "i-lucide-globe",
};
export const toolIcon = (name: string) => ICONS[name] ?? "i-lucide-wrench";
