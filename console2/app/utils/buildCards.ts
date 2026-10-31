// Les cartes de la vue Build, tirées du détail lu au cœur : une par PR non fermée, plus une par issue du jalon sans PR (colonne « Cadrage »).
// Pure, sans Nuxt : testée par buildCards.test.ts. Rien d'inventé : le numéro d'issue est celui que la PR ferme, sinon il est absent.
import type { PullStage, ReleaseDetailView } from "../../contract-guildery/releases.ts";
import type { CardStep, ReleaseCard } from "./releases.ts";

const GITHUB = "https://github.com/";
const picks = (labels: string[] | undefined, prefix: string) => labels?.find((l) => l.startsWith(prefix))?.slice(prefix.length);

// Un lien n'est émis que vers GitHub (https) : toute autre URL est écartée.
export const githubUrl = (u: string | undefined): string | undefined => (u && u.startsWith(GITHUB) ? u : undefined);

// L'étape d'une PR (pr_stage de la passerelle, règle de la v1) → la colonne du Build. `ready` : la PR attend ton verdict (« à toi »).
const COLUMN: Record<PullStage, CardStep> = { building: "building", fixes: "building", review: "review", proving: "review", ready: "awaiting-verdict", mergeq: "landing", merged: "delivered" };

export function buildCards(d: ReleaseDetailView): ReleaseCard[] {
  const titleOf = new Map((d.scope?.tickets ?? []).map((t) => [t.n, t]));
  const prs = (d.build?.pulls ?? []).filter((p) => p.state !== "closed").map((p): ReleaseCard => {
    const url = githubUrl(p.url);
    const issue = p.issues?.[0];
    return {
      id: String(p.n), title: p.title, dept: picks(p.labels, "dept:") ?? "", step: p.stage ? COLUMN[p.stage] : (p.state === "merged" ? "delivered" : p.state === "draft" ? "building" : "review"),
      pr: p.n, ...(p.stage === "ready" ? { needsYou: true } : {}), ...(issue !== undefined ? { issue } : {}), ...(url ? { url } : {}), sinceMin: 0,
    };
  });
  const framing = (d.build?.todo ?? []).map((n): ReleaseCard => {
    const t = titleOf.get(n);
    const url = githubUrl(t?.url);
    return { id: `i${n}`, title: t?.title ?? `#${n}`, dept: t?.dept ?? "", step: "framing", pr: null, issue: n, ...(url ? { url } : {}), sinceMin: 0 };
  });
  return [...framing, ...prs];
}
