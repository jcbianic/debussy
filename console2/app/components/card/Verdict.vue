<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";
import { VERDICT_STEPS } from "~/utils/home";
import { ctaOf, waitLine } from "~/utils/waiting";
import type { ProductionContextView } from "../../../contract-guildery/production";
const props = defineProps<{ card: Card; detail: CardDetail }>();
const emit = defineEmits<{ "open-tab": [tab: "questions" | "echanges"] }>();
const { gw, verdict, threadFor, closable } = useConsole();
// Un vrai cœur n'offre le verdict que s'il l'annonce (`capabilities`) ; la démo (mock) l'annonce toujours.
const canVerdict = computed(() => gw.can("verdict"));
// Un verdict part : les boutons attendent le cœur (le serveur refuse déjà un second verdict) ; la carte, elle, a déjà changé d'étape.
const sending = computed(() => gw.sending(props.card.task));
const { closing, error: closeError, closeCard } = useCloseCard();
const dock = useChatDock();
const toast = useToast();
const { columnOf, after } = useNextDecision();
// Le refus du cœur s'affichait sous la fiche (.close-row, masquée quand la barre porte Fermer) : il passe en toast.
watch(closeError, (message) => {
  if (message) toast.add({ title: L.card.verdict.closeRefused, description: message, color: "error", icon: "i-lucide-circle-alert" });
});

const awaiting = computed(() => VERDICT_STEPS.includes(props.card.step));
// À « À valider » (propre à Self) le verdict porte sur l'avant/après d'une carte construite : Valider (le tick atterrit la branche), non un Go.
const validating = computed(() => (props.card.step as string) === "validation");   // `validation` est propre à Self : hors du StepId de la démo
// Ses mots : Valider / Renvoyer (la carte retourne à sa session avec la note, même verdict `adjust`) ; au cadrage, Go / Ajuster.
// Un périmètre de builder à trancher (`scopeWait`) a ses propres mots : Valider le laisse coder, Renvoyer lui rend ta note, Rejeter ferme la carte.
const words = computed(() => props.card.scopeWait
  ? { ...L.card.verdict.words(true), ask: "À toi : valider le périmètre", adjusted: "Périmètre renvoyé au builder",
      hint: "Après Valider, le builder code dans ce périmètre. Renvoyer lui rend ta note pour qu'il le réécrive ; Rejeter ferme la carte.",
      noteIgnored: "Valider l'ignorerait. Clique Renvoyer pour l'envoyer au builder, ou vide la note." }
  : L.card.verdict.words(validating.value));
const open = computed(() => props.detail.questions.filter((q) => q.status === "open"));
// Questions du cœur : un go reste possible sans réponse, la recommandation du cadreur fait foi (ADR 0005).
const fromCore = computed(() => open.value.some((q) => q.asAtVersion !== undefined));
// Une réponse ou un Ajuster plus récents que le cadrage le mettent « en ajustement » et la carte repasse en « Cadrage » (la passerelle,
// proposition 2026-11-04-d12) : AIOps recadre, Go et Ajuster reviennent avec le cadrage réécrit, à « À trancher ».
const answered = computed(() => props.detail.questions.filter((q) => q.status === "answered" && q.asAtVersion !== undefined));
const reframing = computed(() => props.card.step === "framing" && props.card.framing?.status === "adjusting");
// Recadrée sur un Ajuster plus récent que ta dernière réponse : c'est ta note qu'AIOps a (la règle de la passerelle, steps.adjusting ; la
// carte du client ne porte pas la note, toCard la laisse). Réponses et journal de la fiche sont datés à la même horloge.
const latest = (mins: number[]) => (mins.length ? Math.min(...mins) : Infinity);
const byNote = computed(() => {
  const answer = latest(props.detail.questions.flatMap((q) => (q.status === "answered" && q.answer ? [q.answer.atMin] : [])));
  return !(answer < Infinity && answer <= latest(props.detail.journal.filter((e) => e.kind === "verdict" && e.text.startsWith("Recadrage demandé")).map((e) => e.atMin)));
});
const reframingText = computed(() => byNote.value
  ? { ask: "Attends : AIOps recadre avec ta note", hint: "Go et Ajuster reviennent avec le cadrage réécrit. Rien à renvoyer : ta note est déjà chez AIOps." }
  : { ask: L.card.verdict.reframing, hint: L.card.verdict.reframingHint });
const reframed = computed(() => awaiting.value && !validating.value && props.card.framing?.status === "awaiting-verdict" && !open.value.length && answered.value.length > 0);
const next = computed(() => props.detail.steps.find((s) => s.status === "planned"));
// Le mode du board (proposition 2026-11-04-d16) : en « Les deux », Go part au défaut et un second Go part à l'autre lieu. Le board
// Auto-amélioration seul en a un (le `where` du contexte « self ») ; une carte « À valider » n'a plus de session à placer.
const boardWhere = computed(() => (props.card.context === "self" && !props.card.orchestrated ? ((gw.snapshot.value?.contexts ?? []) as ProductionContextView[]).find((c) => c.id === "self")?.where : undefined));
const other = computed(() => (boardWhere.value?.mode === "both" && !validating.value ? (boardWhere.value.default === "local" ? "cloud" : "local") : null));
const placeOf = (w: "local" | "cloud") => (w === "cloud" ? "dans le cloud de Claude Code" : "sur la machine");
const thread = computed(() => threadFor(props.card.task) ?? threadFor(props.card.session ?? ""));
const note = ref("");
const focused = ref(false);

async function decide(v: "validate" | "adjust" | "reject" | "later", where?: "local" | "cloud") {
  if (sending.value) return;
  if ((v === "adjust" || v === "reject") && !note.value.trim()) { toast.add({ title: L.card.verdict.noteRequired, description: v === "adjust" ? L.card.verdict.adjustNote : L.card.verdict.rejectNote, color: "warning", icon: "i-lucide-pencil-line" }); return; }
  // Une note écrite n'accompagne que Ajuster (Renvoyer) ou Rejeter : « Valider » (ou Go) la perdrait, et la carte partirait sans que la note serve.
  if ((v === "validate") && note.value.trim()) { toast.add({ title: L.card.verdict.noteWritten, description: words.value.noteIgnored, color: "warning", icon: "i-lucide-triangle-alert" }); return; }
  // Go ou Valider : la colonne est relevée avant l'envoi, le verdict déplaçant la carte décidée sans attendre le snapshot.
  const decided = props.card;
  const column = v === "validate" ? columnOf(decided) : [];
  const receipt = where ? await gw.send({ kind: "verdict", task: decided.task, verdict: "validate", where }) : await verdict(decided.task, v, note.value.trim());
  if (!receipt.ok) { toast.add({ title: L.card.verdict.notTaken, description: receipt.error.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  toast.add({ title: where ? `${L.card.verdict.go} : ${where}` : { validate: L.card.verdict.go, adjust: words.value.adjusted, reject: L.card.verdict.rejected, later: L.card.verdict.deferred }[v], ...(v === "validate" ? { description: `${decided.task} · ${decided.title}` } : {}), color: "success", icon: "i-lucide-check" });
  note.value = "";
  // Une rafale de Go : la fiche ouvre aussitôt la suivante qui attend le même verdict sur le même tableau ; aucune, retour au tableau.
  if (v === "validate") { const { next, board } = after(column, decided); await navigateTo(next ? `/board/tasks/${next.task}` : board); }
}
defineShortcuts({ meta_enter: () => awaiting.value && !reframing.value && canVerdict.value && !note.value.trim() && decide("validate") });
const dstatus = computed(() => cardDeliveryStatus(props.card, props.detail.core?.delivery));
const stopped = computed(() => dstatus.value.kind === "stopped");
const nowMs = useState<number>("now", () => Date.now());
const queueLine = computed(() => (props.card.testQueue ? testQueueLine(props.card.testQueue, nowMs.value) : ""));
// Une carte orchestrée qui attend le Director (SUP-5) : sa phrase (la note du superviseur, sinon la question et sa recommandation) et depuis
// quand. Une question mène à l'onglet Échanges ; un Go ou une validation restent ceux de la barre de verdict, sans second bouton.
const cta = computed(() => ctaOf(props.card));
const waited = computed(() => waitLine(props.card, nowMs.value));
const attn = computed(() => !reframing.value && (awaiting.value || open.value.length > 0 || !!cta.value));   // le recadrage attendu n'est pas son tour
const qText = computed(() => (fromCore.value ? L.card.verdict.questionsNoAnswer(open.value.length) : L.card.verdict.questionsOpen(open.value.length)));
</script>

<template>
  <section class="bar" :data-attn="attn || undefined" :data-stopped="stopped || undefined" :data-overdue="card.waitingDirector?.overdue || undefined" :aria-label="L.card.verdict.aria">
    <div class="left">
      <template v-if="reframing">
        <p class="ask"><UIcon name="i-lucide-hourglass" class="size-5 ic" />{{ reframingText.ask }}</p>
        <p class="hint wide">{{ reframingText.hint }}</p>
      </template>
      <template v-else-if="awaiting">
        <p class="ask"><UIcon name="i-lucide-gavel" class="size-5 ic" />{{ open.length && fromCore && !validating ? L.card.verdict.answerOrGo : reframed ? L.card.verdict.reframed(answered.length) : words.ask }}</p>
        <UButton v-if="open.length" :label="qText" icon="i-lucide-message-circle-question" trailing-icon="i-lucide-arrow-right" color="neutral" variant="outline" size="sm" class="qbtn" @click="emit('open-tab', 'questions')" />
        <p v-if="cta" class="hint wide cta">{{ cta.text }}<template v-if="waited"> · {{ waited.text }}</template></p>
        <p v-if="!canVerdict" class="hint">{{ L.card.verdict.noVerdict }}</p>
        <p v-else-if="validating || !open.length" class="hint">{{ words.hint }}</p>
      </template>
      <template v-else-if="card.blocked?.kind === 'framing'">
        <p class="ask stop"><UIcon name="i-lucide-triangle-alert" class="size-5 ic" aria-hidden="true" />{{ L.card.verdict.framingFailed(card.blocked.reason) }}</p>
        <p class="hint wide">{{ L.card.verdict.framingRetry }}</p>
      </template>
      <template v-else-if="stopped">
        <p class="ask stop"><UIcon name="i-lucide-triangle-alert" class="size-5 ic" aria-hidden="true" />{{ L.card.verdict.deliveryStopped(dstatus.cause) }}</p>
        <p class="hint wide">{{ L.card.verdict.deliveryRetry }}</p>
      </template>
      <template v-else-if="card.testQueue?.retryable">
        <p class="ask stop"><UIcon name="i-lucide-triangle-alert" class="size-5 ic" aria-hidden="true" />Les tests de la carte attendent trop : {{ queueLine }}.</p>
        <p class="hint wide">« Relancer » arrête la livraison en cours puis la relance. « Fermer la carte » reste possible.</p>
      </template>
      <template v-else-if="cta">
        <p class="ask"><UIcon name="i-lucide-hand" class="size-5 ic" aria-hidden="true" />{{ cta.text }}</p>
        <p v-if="waited" class="hint wide" :data-warn="waited.overdue || undefined">{{ waited.text }}</p>
      </template>
      <template v-else-if="open.length">
        <p class="ask"><UIcon name="i-lucide-hand" class="size-5 ic" />{{ open.length > 1 ? `${open.length} questions attendent ta réponse` : "Une question attend ta réponse" }}</p>
      </template>
      <template v-else>
        <p class="calm"><UIcon name="i-lucide-check" class="size-4" />Rien n'attend ta décision</p>
        <p v-if="next" class="hint">Prochaine étape : {{ stepLabel(next.step) }}<template v-if="!detail.reduced && next.min > 0">, ~ <span class="num">{{ fmtDuration(next.min) }}</span></template></p>
      </template>
    </div>

    <div v-if="awaiting && !reframing && canVerdict" class="note" @focusin="focused = true" @focusout="focused = false">
      <UTextarea v-model="note" :rows="focused || note ? 3 : 1" autoresize :maxrows="5" :placeholder="words.placeholder" class="w-full" aria-label="Note du verdict" />
    </div>
    <div v-else class="grow" />

    <div class="acts">
      <template v-if="awaiting">
        <template v-if="canVerdict && !reframing">
        <UButton :label="words.go" icon="i-lucide-check" size="xl" :loading="sending" :disabled="sending" :title="boardWhere && !validating ? `La session part ${placeOf(boardWhere.default)}` : undefined" @click="decide('validate')"><template #trailing><UKbd value="meta" /><UKbd value="enter" /></template></UButton>
        <UButton v-if="other" :label="`Go ${other}`" :icon="other === 'cloud' ? 'i-lucide-cloud' : 'i-lucide-laptop'" color="primary" variant="soft" size="lg" :loading="sending" :disabled="sending" :title="`La session part ${placeOf(other)}`" @click="decide('validate', other)" />
        <UButton :label="words.adjust" :icon="words.adjustIcon" color="neutral" variant="outline" size="lg" :loading="sending" :disabled="sending" @click="decide('adjust')" />
        <UButton v-if="gw.can('later')" :label="L.card.verdict.later" icon="i-lucide-clock" color="neutral" variant="ghost" size="lg" :disabled="sending" :title="L.card.verdict.laterHint" @click="decide('later')" />
        <UButton label="Rejeter" icon="i-lucide-x" color="error" variant="ghost" size="lg" :disabled="sending" @click="decide('reject')" />
        </template>
      </template>
      <template v-else-if="stopped || card.blocked || card.testQueue?.retryable">
        <CardRetryButton :task="card.task" size="lg" :orchestrated="!!card.orchestrated" />
        <UButton v-if="closable(card) && (stopped || card.blocked)" label="Fermer" icon="i-lucide-circle-x" color="neutral" variant="outline" size="lg" :disabled="closing" :aria-label="`Fermer la carte ${card.task}`" @click="closeCard(card.task)" />
      </template>
      <UButton v-else-if="cta?.action === 'tab:echanges'" :label="L.waiting.answer" size="lg" icon="i-lucide-message-circle-reply" trailing-icon="i-lucide-arrow-right" :aria-label="L.waiting.answerAria(card.task)" @click="emit('open-tab', 'echanges')" />
      <UButton v-else-if="open.length && !reframing" label="Voir la question" size="lg" icon="i-lucide-message-circle-question" @click="emit('open-tab', 'questions')" />
      <UButton v-if="thread" label="Orchestration" icon="i-lucide-messages-square" color="neutral" variant="outline" :aria-label="`Orchestration${thread.unread ? `, ${thread.unread} non lus` : ''}`" @click="dock.show(thread.id)">
        <template v-if="thread.unread" #trailing><span class="badge num">{{ thread.unread }}</span></template>
      </UButton>
    </div>
  </section>
</template>

<style scoped>
.bar { display: flex; align-items: center; gap: 12px 20px; flex-wrap: wrap; padding: 10px 84px 10px 28px; margin: 0 -28px -48px; background: var(--sk-raised); border-top: 1px solid var(--sk-line2); box-shadow: 0 -6px 18px color-mix(in oklab, var(--sk-ink) 10%, transparent); position: sticky; bottom: 0; z-index: 20; }
.bar[data-attn] { min-height: 76px; padding-top: 12px; padding-bottom: 12px; background: color-mix(in oklab, var(--sk-human) 11%, var(--sk-raised)); border-top: 2px solid var(--sk-human); box-shadow: 0 -10px 28px color-mix(in oklab, var(--sk-ink) 20%, transparent); animation: rise .35s cubic-bezier(.2, .8, .2, 1) both; }
@keyframes rise { from { transform: translateY(16px); opacity: 0; } }
.left { display: flex; flex-direction: column; gap: 4px; min-width: 200px; }
.left p { margin: 0; }
.ask { display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 700; } .ic { color: var(--sk-human); }
.calm { display: flex; align-items: center; gap: 7px; font-size: 14px; color: var(--sk-ink2); }
.hint { font-size: 12.5px; color: var(--sk-ink2); max-width: 34ch; }
.bar[data-stopped] { min-height: 64px; background: color-mix(in oklab, var(--sk-bad) 8%, var(--sk-raised)); border-top: 2px dashed var(--sk-bad); }
.bar[data-overdue] { border-top-color: var(--sk-warn); }
.hint[data-warn] { color: var(--sk-warn); font-weight: 600; }
.ask.stop { font-size: 15px; } .ask.stop .ic { color: var(--sk-bad); flex: none; } .hint.wide { max-width: 80ch; }
.qbtn { align-self: flex-start; }
.note { flex: 1 1 260px; min-width: 260px; max-width: 560px; }
.note :deep(textarea) { white-space: pre-wrap; }
.note :deep(textarea::placeholder) { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.grow { flex: 1; }
.acts { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-left: auto; }
.badge { display: inline-grid; place-items: center; min-width: 18px; height: 18px; padding: 0 5px; border-radius: 99px; background: var(--sk-human); color: var(--sk-human-on); font-size: 11px; font-weight: 700; }
</style>
