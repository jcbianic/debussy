// Le chargement du détail d'une carte : LA décision démo / cœur (`demo`), le détail lu au cœur (`/api/card/<tâche>`, ADR 0004), son état
// (`status`, `reload`) et le détail de base qui en découle. Aucune écriture ici.
import type { ComputedRef, Ref } from "vue";
import { detailFor } from "~/data/detail";
import type { CardDetailView } from "@contract";
import { cardMode } from "~/utils/cardMode";
import { reducedDetail } from "~/utils/cardGuard";
import { proofUrl, toCardDetail } from "~/utils/cardView";
import { rowsOf, type ExchangeRow } from "~/utils/exchanges";
import type { Card, CardDetail, Step } from "~/data/types";

const CLOSED = ["delivered", "rejected"];
const emptyDetail = (task: string): CardDetail => ({
  task, description: "", steps: [], questions: [], runs: [], evidence: { tests: [], captures: [], journal: [] }, graph: { nodes: [], edges: [] }, journal: [],
});

// Fonctionnalités de la fiche : toutes disponibles = démo mock (fiche complète simulée).
const CARD_FEATURES = ["card-usage", "card-diff", "card-runs", "card-metrics", "card-questions", "card-comments", "card-thread", "card-pistes", "card-visual", "card-postmortem"] as const;
export type CoreEntry = { view?: CardDetailView; at: number; loading: boolean; error?: string };
const inflight = new Set<string>();
let clockTimer: ReturnType<typeof setInterval> | undefined;

export function useCardLoad(id: ComputedRef<string>, card: ComputedRef<Card | undefined>, steps: Readonly<Ref<Step[]>>, gw: ReturnType<typeof useGateway>) {
  // LA décision : sur un vrai cœur, le détail vient de /api/card/<tâche> (ADR 0004) ; la démo mock (rien d'indisponible) garde la fiche
  // complète simulée. `demo` vrai = démo ; faux = cœur, où seules les sections que le cœur produit existent.
  // Un cœur qui produit toutes les sections (tranche 5 : le post-mortem aussi) n'est pas pour autant la démo : seul le mock (pas de CONSOLE_CORE_URL) est simulé.
  const demo = computed(() => !gw.live.value && CARD_FEATURES.every((f) => gw.has(f)));

  // Détail du cœur, par tâche. Une erreur du détail ne casse ni le cadrage ni le verdict (ils viennent du snapshot).
  const core = useState<Record<string, CoreEntry>>("card-core", () => ({}));
  const clock = useState("card-clock", () => Date.now());
  if (import.meta.client && !clockTimer) clockTimer = setInterval(() => { clock.value = Date.now(); }, 30_000);
  const entry = computed(() => core.value[id.value]);
  const status = computed<"mock" | "loading" | "error" | "ready">(() => {
    if (demo.value) return "mock";
    const e = entry.value;
    if (e?.error && (!e.view || e.view.rev !== card.value?.rev)) return "error";
    return e?.view ? "ready" : "loading";
  });
  const refreshing = computed(() => !!entry.value?.loading && !!entry.value.view);
  async function load(task: string, rev: string | undefined) {
    const key = `${task}:${rev ?? ""}`;
    if (inflight.has(key)) return;
    inflight.add(key);
    const prev = core.value[task];
    core.value = { ...core.value, [task]: { ...prev, at: prev?.at ?? Date.now(), loading: true } };
    try {
      const view = await gw.get<CardDetailView>(`/api/card/${encodeURIComponent(task)}`);
      core.value = { ...core.value, [task]: { view, at: Date.now(), loading: false } };
    } catch (e) {
      const err = e as { data?: { message?: string }; statusMessage?: string; message?: string };
      core.value = { ...core.value, [task]: { ...(core.value[task] ?? { at: Date.now() }), loading: false, error: err.data?.message ?? err.statusMessage ?? err.message ?? "détail indisponible" } };
    } finally {
      inflight.delete(key);
    }
  }
  const reload = () => load(id.value, card.value?.rev);
  // Après une action : relit le détail tout de suite (clé unique : jamais dédoublonné avec un chargement en vol), sans attendre le flux.
  const reloadNow = () => load(id.value, `maj-${Date.now()}`);
  const closed = computed(() => CLOSED.includes(card.value?.step ?? ""));
  // Recharge quand la carte change (son `rev` dans le snapshot), jamais sur la seule horloge.
  if (import.meta.client) {
    watch([id, () => card.value?.rev, demo], ([task, rev, isDemo]) => {
      if (isDemo || !card.value) return;
      const have = core.value[task]?.view;
      if (have && (rev === undefined || have.rev === rev)) return;
      load(task, rev);
    }, { immediate: true });
  }

  const baseDetail = computed(() => {
    const c = card.value;
    if (!c) return emptyDetail(id.value);
    if (demo.value) return detailFor(c);
    const e = entry.value;
    if (!e?.view) return reducedDetail(c, steps.value.map((s) => s.id));
    const d = toCardDetail(e.view, Math.max(clock.value, e.at), { closed: closed.value });
    return d.description ? d : { ...d, description: c.description ?? "" };
  });
  const mode = computed(() => cardMode(demo.value));
  return { demo, mode, core, entry, status, refreshing, reload, reloadNow, closed, baseDetail };
}

// Le prototype d'une carte (`card-proto`) : les écrans que le cœur sert avant le Go, lus du détail déjà chargé (même état que useCardLoad).
// Une URL hors de la route `artifact` de la carte est écartée (proofUrl) ; [] en démo mock ou sans écran : l'onglet n'existe pas.
export type ProtoScreen = { id: string; name: string; src: string; caption?: string };
export function useCardProto(id: ComputedRef<string>) {
  const core = useState<Record<string, CoreEntry>>("card-core", () => ({}));
  return computed<ProtoScreen[]>(() => (core.value[id.value]?.view?.proto?.screens ?? []).flatMap((s) => {
    const src = proofUrl(s.url, id.value);
    return src ? [{ id: s.id, name: s.name, src, ...(s.caption ? { caption: s.caption } : {}) }] : [];
  }));
}

// Les livrables d'une carte (`card-deliverables`) : ce que sa session a déposé hors paires et prototype, sa note de preuve, le rapport de l'étude,
// lus du détail déjà chargé. Une URL hors de la route `artifact` de la carte est écartée (proofUrl) ; [] en démo mock ou sans livrable : pas d'onglet.
export type Deliverable = { id: string; name: string; kind: "image" | "video" | "text"; source: "session" | "note" | "report"; src: string; at: string };
export function useCardDeliverables(id: ComputedRef<string>) {
  const core = useState<Record<string, CoreEntry>>("card-core", () => ({}));
  return computed<Deliverable[]>(() => (core.value[id.value]?.view?.deliverables?.files ?? []).flatMap((f) => {
    const src = proofUrl(f.url, id.value);
    return src ? [{ id: f.id, name: f.name, kind: f.kind, source: f.source, src, at: f.at }] : [];
  }));
}

// Les échanges d'une carte orchestrée (`card-exchanges`) : son journal, lu du détail déjà chargé (même état que useCardLoad). Une URL de preuve hors
// de la route `artifact` de la carte est écartée (rowsOf) ; [] en démo mock, pour une carte classique ou sans journal : pas d'onglet.
export function useCardExchanges(id: ComputedRef<string>) {
  const core = useState<Record<string, CoreEntry>>("card-core", () => ({}));
  return computed<ExchangeRow[]>(() => rowsOf(core.value[id.value]?.view?.exchanges, id.value));
}
