// Le modèle pur de l'instance dans la console : les formes que rend la passerelle (GET /instance, /instance/update, /instance/upkeep) et ce qu'on
// en dit. Sans Vue ni Nuxt ; testé par `pnpm test`.
import type { Tone } from "~/utils/tone";

/** La définition d'une instance (son `debussy.toml`). */
export interface Instance { folder: string; id: string; name: string; version: string; icon: string | null; product: string | null }
/** Ce qui tourne : la version de Debussy, le checkout d'où il tourne (null : installé), et l'instance (null : Debussy tourne nu). */
export interface About { debussy: string; checkout?: string | null; instance: Instance | null }
/** Les versions de Debussy publiées au-dessus de celle qui tourne. */
export interface UpdateCheck { running: string; latest: string | null; behind: string[]; up_to_date: boolean; source: string; checked_at: string }

export interface Fact { label: string; value: string; mono?: boolean }

/** Les faits de ce qui tourne, dans l'ordre où on les lit. */
export function aboutFacts(a: About): Fact[] {
  const debussy = [
    { label: "Debussy", value: a.debussy, mono: true },
    ...(a.checkout ? [{ label: "Checkout de Debussy", value: a.checkout, mono: true }] : []),
  ];
  if (!a.instance) return [{ label: "Instance", value: "aucune : Debussy tourne nu (pas de debussy.toml)" }, ...debussy];
  const i = a.instance;
  return [
    { label: "Instance", value: i.name },
    { label: "Identifiant", value: i.id, mono: true },
    { label: "Product", value: i.product ?? "", mono: true },
    { label: "Version de l'instance", value: i.version, mono: true },
    ...debussy,
    { label: "Dossier", value: i.folder, mono: true },
  ];
}

/** Ce que dit une vérification : à jour, en retard de N versions, ou rien de publié encore. */
export function updateVerdict(c: UpdateCheck): { tone: Tone; text: string } {
  if (c.latest === null) return { tone: "neutral", text: "Aucune version de Debussy n'est encore publiée." };
  if (c.up_to_date) return { tone: "ok", text: `À jour (dernière version : ${c.latest}).` };
  const n = c.behind.length;
  return { tone: "warn", text: `${n} version${n > 1 ? "s" : ""} en retard : ${c.behind.join(", ")}.` };
}

/** Ce que dit la pastille de l'en-tête quand Debussy est en retard ; null : rien à dire (à jour, rien de publié, pas encore vérifié). */
export function updatePill(c: UpdateCheck | null | undefined): string | null {
  return c?.behind.length ? `Debussy ${c.latest} disponible` : null;
}

/** Le nom que la console montre : celui de l'instance, ou « Debussy » quand il tourne nu. */
export const displayName = (a: About | null | undefined): string => a?.instance?.name ?? "Debussy";

/** La session de l'instance, telle que la passerelle la rend : ce que la page en montre. */
export interface InstanceSession { id: string; name: string; status: string; title: string; pending: number }
/** L'entretien de l'instance (GET /instance/upkeep) : sa session, sa définition telle que son fichier la dit maintenant, et le redémarrage. */
export interface Upkeep { session: InstanceSession | null; defined: Instance | null; problem: string; changed: boolean; restarting: boolean; updating: boolean }
/** Ce que rend une parole à la session de l'instance (POST /instance/session). */
export interface InstanceTold { outcome: "started" | "resumed" | "queued" | "held"; session: string; name: string; why: string }

/** Ce que la page dit de la définition : rien quand le fichier dit ce qui tourne, sinon ce qui se passe ou ce qu'il faut faire. */
export function upkeepNotice(u: Upkeep | null | undefined): { tone: "bad" | "info"; text: string } | null {
  if (!u) return null;
  if (u.updating) return { tone: "info", text: "Mise à jour demandée : Debussy tire son dépôt, se resynchronise et repart sur le nouveau code ; la console revient dans une minute ou deux." };
  if (u.restarting) return { tone: "info", text: "Redémarrage demandé : la passerelle et la console reviennent dans quelques secondes." };
  if (u.problem) return { tone: "bad", text: `debussy.toml ne se lit pas : ${u.problem}` };
  if (u.changed) return { tone: "info", text: "La définition a changé depuis le démarrage : redémarrez pour l'appliquer." };
  return null;
}

/** Le chemin de la page d'une session, où se tient sa conversation. */
export const instanceSessionPath = (name: string): string => `/sessions/${encodeURIComponent(name)}`;
