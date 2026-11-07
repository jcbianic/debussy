// Les pistes d'une carte : en choisir une, et commenter les artefacts (pistes, écrans) en brouillon avant de les renvoyer à la session.
// Choisir : `demo` retient le choix sur place (il se change) et le poste au fil et au journal ; `core` envoie la commande (il se fait une fois).
import type { ArtifactComment, CardDetail } from "~/data/types";
import { artFeedbackJournal, artFeedbackMessage, artLabel, draftsOf, markSent, newArtComment } from "~/utils/cardDemo";
import type { CardAct } from "./act";
import type { CardCtx } from "./context";
import type { CardTrail } from "./trail";
import { DONE, type ActionResult } from "./types";

export function usePistes(ctx: CardCtx, a: CardAct, trail: CardTrail) {
  const { id, gw, demo } = ctx;
  const chosenState = useState<Record<string, string>>("card-piste-chosen", () => ({}));

  const demoChoose = (pisteId: string): Promise<ActionResult> => {
    const p = ctx.baseDetail.value.pistes?.pistes.find((x) => x.id === pisteId);
    if (!p) return DONE;
    chosenState.value = { ...chosenState.value, [id.value]: pisteId };
    const text = `Piste choisie : ${p.title}`;
    trail.say("verdict", text, "pc");
    trail.journal("verdict", text);
    return DONE;
  };
  const coreChoose = (pisteId: string): Promise<ActionResult> => a.act("piste", { kind: "choose-piste", task: id.value, piste: pisteId });
  const choosePiste = (pisteId: string) => (demo.value ? demoChoose : coreChoose)(pisteId);
  const can = computed(() => ({ piste: demo.value || gw.can("choose-piste") }));
  const patch = (d: CardDetail): CardDetail => {
    const chosen = chosenState.value[id.value];
    return d.pistes && chosen ? { ...d, pistes: { ...d.pistes, chosen } } : d;
  };
  return { choosePiste, can, patch };
}

// Les retours sur les artefacts (pistes, écrans) : brouillons, puis envoyés d'un coup au fil de la tâche. Une annotation de démo (`annotatesArtifacts`) : sur un cœur, l'onglet ne les propose pas.
export function useAnnotations(ctx: CardCtx, trail: CardTrail) {
  const { id } = ctx;
  const state = useState<Record<string, ArtifactComment[]>>("card-art-comments", () => ({}));
  const artComments = computed<ArtifactComment[]>(() => state.value[id.value] ?? []);
  const artDraftCount = computed(() => draftsOf(artComments.value).length);
  const set = (l: ArtifactComment[]) => { state.value = { ...state.value, [id.value]: l }; };
  function addArtComment(scope: ArtifactComment["scope"], target: string, text: string) {
    const c = newArtComment(artComments.value, scope, target, text, Date.now());
    if (c) set([...artComments.value, c]);
  }
  const removeArtComment = (cid: string) => set(artComments.value.filter((c) => c.id !== cid));
  function sendArtComments() {
    const drafts = draftsOf(artComments.value);
    if (!drafts.length) return;
    set(markSent(artComments.value));
    const base = ctx.baseDetail.value;
    trail.say("intervention", artFeedbackMessage(drafts, (c) => artLabel(c, base.pistes, base.visual)), "ac");
    trail.journal("message", artFeedbackJournal(drafts.length));
  }
  return { artComments, artDraftCount, addArtComment, removeArtComment, sendArtComments };
}
