import type { CardTestQueue } from "@contract";

const MIN = 60_000;
const minutes = (ms: number) => (ms < MIN / 2 ? "moins d'1 min" : `${Math.round(ms / MIN)} min`);
const rank = (n: number) => (n === 1 ? "1er" : `${n}e`);

// La ligne d'état de la file de tests d'une carte : « Tests en file, 2e, depuis 4 min » ou « Tests en cours depuis 6 min, délai dans 4 min ».
// Les instants viennent du snapshot (stables) : les durées se calculent ici, à l'heure de la lecture.
export function testQueueLine(queue: CardTestQueue, nowMs: number): string {
  const since = minutes(Math.max(0, nowMs - Date.parse(queue.since)));
  if (queue.state === "queued") return `Tests en file${queue.position === undefined ? "" : `, ${rank(queue.position)}`}, depuis ${since}${queue.requeues > 0 ? ` (remise en file ×${queue.requeues})` : ""}`;
  const left = queue.deadline === undefined ? undefined : Date.parse(queue.deadline) - nowMs;
  return `Tests en cours depuis ${since}${left === undefined ? "" : left <= 0 ? ", délai dépassé" : `, délai dans ${minutes(left)}`}${queue.requeues > 0 ? ` (remise en file ×${queue.requeues})` : ""}`;
}
