// Les retours sur le diff : brouillons locaux, puis envoyés d'un coup. `demo` garde tout en local et le poste au fil et au journal ; `core` envoie une commande
// `comment`, et les retours journalisés reviennent du détail du cœur (seuls les brouillons restent locaux).
import { MAX_COMMENTS } from "@contract";
import type { DiffComment } from "~/data/types";
import { diffFeedbackJournal, diffFeedbackMessage, draftsOf, markSent, newDiffComment } from "~/utils/cardDemo";
import type { CardAct } from "./act";
import type { CardCtx } from "./context";
import type { CardTrail } from "./trail";
import type { ActionResult } from "./types";

export function useReview(ctx: CardCtx, a: CardAct, trail: CardTrail) {
  const { id, gw, demo } = ctx;
  const state = useState<Record<string, DiffComment[]>>("card-diff-comments", () => ({}));
  const local = computed(() => state.value[id.value] ?? []);
  const setLocal = (l: DiffComment[]) => { state.value = { ...state.value, [id.value]: l }; };
  const comments = computed<DiffComment[]>(() => (demo.value ? local.value : [...(ctx.baseDetail.value.comments ?? []), ...draftsOf(local.value)]));
  const draftCount = computed(() => draftsOf(local.value).length);
  function addComment(file: string, hunk: number, line: number, text: string) {
    const c = newDiffComment(local.value, file, hunk, line, text, Date.now());
    if (c) setLocal([...local.value, c]);
  }
  const removeComment = (cid: string) => setLocal(local.value.filter((c) => c.id !== cid));

  async function sendDemo(): Promise<ActionResult> {
    const drafts = draftsOf(local.value);
    if (drafts.length) {
      setLocal(markSent(local.value));
      trail.say("intervention", diffFeedbackMessage(drafts), "dc");
      trail.journal("message", diffFeedbackJournal(drafts.length));
    }
    return { ok: true };
  }
  async function sendCore(): Promise<ActionResult> {
    const drafts = draftsOf(local.value);
    if (!drafts.length) return { ok: false, message: "Aucun retour en brouillon" };
    if (drafts.length > MAX_COMMENTS) return { ok: false, message: `${MAX_COMMENTS} retours au plus par lot : supprime-en ${drafts.length - MAX_COMMENTS}` };
    const r = await a.act("comments", { kind: "comment", task: id.value, comments: drafts.map((c) => ({ file: c.file, hunk: c.hunk, line: c.line, text: c.text })) });
    // Un seul lot : les brouillons partent ensemble, puis le brouillon local est vidé (les retours reviennent du cœur).
    if (r.ok) setLocal(local.value.filter((c) => c.status !== "draft"));
    return r;
  }
  const sendComments = () => (demo.value ? sendDemo : sendCore)();
  const can = computed(() => ({ comment: demo.value || gw.can("comment") }));
  return { comments, draftCount, addComment, removeComment, sendComments, can };
}
