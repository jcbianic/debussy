// The instance's pure model in the console: the shapes the gateway returns (GET /instance, /instance/update, /instance/upkeep) and what is said
// of them. Without Vue or Nuxt; tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";

/** An instance's definition (its `debussy.toml`); `dev`: a dev instance, which runs Debussy from its checkout. */
export type Instance = Schemas["Instance"];
/** What runs: Debussy's version, the checkout it runs from (null: installed), and the instance (null: Debussy runs bare). */
export type About = Schemas["About"];
/** The versions of Debussy above the one that runs: its published tags, or (`by: "commit"`, a dev instance) the commits of the branch
 * its checkout follows. */
export type UpdateCheck = Schemas["UpdateCheck"];

export interface Fact { label: string; value: string; mono?: boolean }

/** The facts of what runs, in the order they are read. */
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

/** How many versions (or commits, for a dev instance) Debussy is behind, in words. */
export function updateLag(c: UpdateCheck): string {
  const n = c.behind.length;
  return `${n} ${c.by === "commit" ? "commit" : "version"}${n > 1 ? "s" : ""}`;
}

/** What a check says: up to date, N versions (or commits) behind, or nothing published yet. */
export function updateVerdict(c: UpdateCheck): { tone: Tone; text: string } {
  if (c.latest === null) return { tone: "neutral", text: "Aucune version de Debussy n'est encore publiée." };
  if (c.by === "commit") {
    if (c.up_to_date) return { tone: "ok", text: `À jour avec ${c.source} (${c.latest}).` };
    return { tone: "warn", text: `${updateLag(c)} en retard sur ${c.source} (dernier : ${c.latest}).` };
  }
  if (c.up_to_date) return { tone: "ok", text: `À jour (dernière version : ${c.latest}).` };
  return { tone: "warn", text: `${updateLag(c)} en retard : ${c.behind.join(", ")}.` };
}

/** What the header's pill says when Debussy is behind; null: nothing to say (up to date, nothing published, not checked yet). */
export function updatePill(c: UpdateCheck | null | undefined): string | null {
  if (!c?.behind.length) return null;
  return c.by === "commit" ? `${updateLag(c)} à tirer` : `Debussy ${c.latest} disponible`;
}

/** The word set on the console's brand: « dev » for a dev instance, nothing otherwise. */
export const instanceTag = (a: About | null | undefined): string | undefined => (a?.instance?.dev ? "dev" : undefined);

/** The name the console shows: the instance's, or « Debussy » when it runs bare. */
export const displayName = (a: About | null | undefined): string => a?.instance?.name ?? "Debussy";

/** The instance's session, as the gateway returns it: what the page shows of it. */
export interface InstanceSession { id: string; name: string; status: string; title: string; pending: number }
/** The instance's upkeep (GET /instance/upkeep): its session, its definition as its file says it now, and the restart. */
export interface Upkeep { session: InstanceSession | null; defined: Instance | null; problem: string; changed: boolean; restarting: boolean; updating: boolean }
/** What a word to the instance's session returns (POST /instance/session). */
export interface InstanceTold { outcome: "started" | "resumed" | "queued" | "held"; session: string; name: string; why: string }

/** What the page says of the definition: nothing when the file says what runs, otherwise what is happening or what is to be done. */
export function upkeepNotice(u: Upkeep | null | undefined): { tone: "bad" | "info"; text: string } | null {
  if (!u) return null;
  if (u.updating) return { tone: "info", text: "Mise à jour demandée : Debussy tire son dépôt et prépare la nouvelle version pendant qu'il tourne, puis repart sur le nouveau code ; la console ne s'interrompt qu'une seconde environ." };
  if (u.restarting) return { tone: "info", text: "Redémarrage demandé : la passerelle et la console reviennent dans quelques secondes." };
  if (u.problem) return { tone: "bad", text: `debussy.toml ne se lit pas : ${u.problem}` };
  if (u.changed) return { tone: "info", text: "La définition a changé depuis le démarrage : redémarrez pour l'appliquer." };
  return null;
}

/** The path of a session's page, where its conversation is. */
export const instanceSessionPath = (name: string): string => `/sessions/${encodeURIComponent(name)}`;
