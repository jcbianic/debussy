// Le modèle pur de l'instance dans la console : les formes que rend la passerelle (GET /instance, GET /instance/update) et ce qu'on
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

/** Le nom que la console montre : celui de l'instance, ou « Debussy » quand il tourne nu. */
export const displayName = (a: About | null | undefined): string => a?.instance?.name ?? "Debussy";
