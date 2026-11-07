// Le compte et le quota du snapshot, tels que les écrans les affichent. Fonctions pures : l'instant est passé.
// Fichier sans dépendance Nuxt : importable par les tests (node --test).
import type { QuotaView } from "@contract";

const MIN = 60_000;

export const fmtReset = (iso: string | undefined, now: number) => {
  if (!iso) return { resetsInMin: 0, resetAt: "" };
  const at = new Date(iso);
  const sameDay = at.toDateString() === new Date(now).toDateString();
  return {
    resetsInMin: Math.max(0, (at.getTime() - now) / MIN),
    resetAt: sameDay ? at.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) : at.toLocaleDateString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" }).replace(",", ""),
  };
};

// `loggedIn` n'est porté que quand le cœur le dit (Guildery : `claude auth status`) ; `expected` ne dit que « aucun écart signalé ».
export const accountOf = (q: QuotaView | undefined) =>
  q && q.account.known ? { email: q.account.email ?? "compte inconnu", org: q.account.organization ?? "", plan: q.account.subscription ?? "", expected: !q.mismatch, mismatch: q.mismatch, ...(q.account.loggedIn === undefined ? {} : { loggedIn: q.account.loggedIn }) } : null;

// `endTarget` : la cible de la fenêtre de 7 jours (réglage de la console, rythme linéaire).
export const quotaOf = (q: QuotaView | undefined, now: number, endTarget: number) => {
  const five = q?.fiveHour && { percent: q.fiveHour.percent, ...fmtReset(q.fiveHour.resetsAt, now) };
  const seven = q?.sevenDay && (() => {
    const r = fmtReset(q.sevenDay.resetsAt, now);
    const elapsed = Math.min(1, Math.max(0, 1 - r.resetsInMin / (7 * 24 * 60)));
    return { percent: q.sevenDay.percent, ...r, endTarget, target: Math.round(elapsed * endTarget) };
  })();
  return q ? { probedMin: q.probedAt ? Math.max(0, (now - Date.parse(q.probedAt)) / MIN) : null, fiveHour: five, sevenDay: seven, error: q.error } : null;
};
