import { ref } from "vue";
import type { Receipt } from "@contract";

// L'envoi d'une nouvelle tâche, optimiste : la modale se ferme au clic, un toast « Envoi au cadrage… » attend le reçu du cœur
// puis devient « Tâche <id> créée » ; un refus ou une panne rouvre la modale avec le texte saisi et l'alerte, rien n'est perdu.
export type CardMode = "classic" | "orchestrated";
// Le mode de la carte ne se choisit que pour Self (et seulement si la passerelle le sert : `board` défini) ; production : aucun.
export const cardModeFor = (target: string, chosen: CardMode | undefined): CardMode | undefined => (target === "self" ? chosen : undefined);
type Deps = {
  send: (description: string, target: string, cardMode?: CardMode, screen?: string) => Promise<Receipt>;
  // La modale : fermée et vidée au clic ; rouverte avec le texte et le refus en cas d'échec.
  close: () => void;
  restore: (text: string, target: string, error: string, screen?: string) => void;
  // Le toast d'envoi ; renvoie de quoi le passer en confirmation ou le retirer.
  pending: (target: string) => { created: (task: string | undefined) => void; dismiss: () => void };
};

// La page d'où naît une idée de Self, jointe au cadrage (`screen` de la commande `problem`) : le chemin de la route tel quel, avec le seul
// paramètre « vue » (l'onglet de la fiche). La passerelle refuse tout ce qui n'est pas /^\S{1,200}$/ : on ne l'envoie donc jamais, on rend undefined.
const SCREEN = /^\S{1,200}$/;
export function ideaScreen(route: { path: string; query?: Record<string, unknown> }, target = "self"): string | undefined {
  if (target !== "self" || !SCREEN.test(route.path)) return undefined;
  const vue = route.query?.vue;
  const withVue = typeof vue === "string" && vue ? `${route.path}?vue=${encodeURIComponent(vue)}` : undefined;
  return withVue && SCREEN.test(withVue) ? withVue : route.path;
}

export function createNewTaskSubmit(deps: Deps) {
  // Le garde-fou anti-double envoi : un seul envoi à la fois, même la modale rouverte entre-temps.
  const sending = ref(false);
  async function submit(text: string, target: string, cardMode?: CardMode, screen?: string): Promise<void> {
    if (!text.trim() || sending.value) return;
    sending.value = true;
    deps.close();
    const toast = deps.pending(target);
    let receipt: Receipt;
    try {
      receipt = await deps.send(text, target, cardMode, screen);
    } catch (e) {
      receipt = { ok: false, error: { code: "unavailable", message: (e as Error).message || String(e) } };
    }
    sending.value = false;
    if (receipt.ok) { toast.created(receipt.task); return; }
    toast.dismiss();
    deps.restore(text, target, receipt.error.message, screen);
  }
  return { sending, submit };
}

// D'où s'ouvre la modale (proposition 2026-11-04-d17) : le « + » d'un board (son contexte ; absent sur le board de production non filtré),
// le FAB, ou l'écran (le bouton de la sidebar sur une carte, ⌘J), qui lit le contexte de ce qu'il montre.
export type NewTaskOrigin = { from: "board"; context?: string } | { from: "fab" } | { from: "screen" };

// Le contexte d'un board : Self pour l'auto-amélioration, le contexte filtré pour la production, aucun quand elle montre tous ses contextes.
export const boardContext = (kind: string, filter: string): string | undefined =>
  kind === "self" ? "self" : filter !== "all" && filter !== "self" ? filter : undefined;

// Le contexte de l'écran : celui de la carte affichée, sinon celui du board (filtré), sinon aucun (l'Accueil, une release, les conversations…).
export function screenContext(s: { path: string; card?: string; filter: string }): string | undefined {
  if (s.card) return s.card;
  const m = /^\/board\/(self|production)(?:[/?#]|$)/.exec(s.path);
  return m ? boardContext(m[1]!, s.filter) : undefined;
}

// L'onglet actif à l'ouverture. « + » d'un board → son contexte (production non filtrée : le dernier envoyé s'il est de production, sinon
// le premier contexte de production) ; FAB → Self ; sidebar et ⌘J → le contexte de l'écran, sinon le dernier envoyé, sinon Self.
// `known` : les contextes de l'instance (Self compris) ; un contexte qu'elle ne déclare plus ne se choisit pas.
export function newTaskContext(origin: NewTaskOrigin, s: { known: string[]; screen?: string; last?: string }): string {
  const ok = (c?: string) => (c && (c === "self" || s.known.includes(c)) ? c : undefined);
  if (origin.from === "fab") return "self";
  if (origin.from === "board") {
    const last = ok(s.last);
    return ok(origin.context) ?? (last && last !== "self" ? last : s.known.find((c) => c !== "self")) ?? "self";
  }
  return ok(s.screen) ?? ok(s.last) ?? "self";
}
