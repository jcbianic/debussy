<script setup lang="ts">
import type { Card, CardDetail, CardQuestion } from "~/data/types";

import { CLARIFY_TIMEOUT_MIN } from "~/composables/useCardDetail";
import { batchMode, pendingAnswers, sendLabel } from "~/utils/answerDraft";
const props = defineProps<{ card: Card; detail: CardDetail }>();
const { answer, sendAnswers, answerDrafts, setAnswerDraft, clearAnswerDrafts, askClarification, detail: live, full, can, isSending, closed } = useCardDetail(props.card.task);
const toast = useToast();

// L'état vivant vient du composable (tours, réponses) ; la prop sert de repli.
const questions = computed(() => (live.value.questions.length ? live.value.questions : props.detail.questions));
const open = computed(() => questions.value.filter((q) => q.status === "open").sort((a, b) => b.atMin - a.atMin));
// Carte close : une question restée sans réponse ne peut plus en recevoir (le cœur refuse).
const lapsed = computed(() => questions.value.filter((q) => q.status === "lapsed"));
const done = computed(() => questions.value.filter((q) => q.status === "answered").sort((a, b) => (a.answer?.atMin ?? 0) - (b.answer?.atMin ?? 0)));

const pos = ref(0);
watch(() => open.value.length, (n) => { if (pos.value >= n) pos.value = Math.max(0, n - 1); });
const q = computed<CardQuestion | undefined>(() => open.value[pos.value]);
const ask = ref("");
watch(() => q.value?.id, () => { ask.value = ""; });
// Plus rien d'ouvert : les questions répondues (gardées après le recadrage, lues du fil) se montrent d'emblée.
const showDone = ref(open.value.length === 0);
// Ta réponse plus récente que le cadrage (la passerelle le met « en ajustement ») : AIOps recadre avec elle.
const reframing = computed(() => !full.value && props.card.framing?.status === "adjusting" && done.value.some((x) => (x.answer?.atMin ?? Infinity) <= props.card.sinceMin));
const openThreads = ref<Set<string>>(new Set());

const rec = computed(() => (q.value?.recommendation ? q.value.options.find((o) => o.id === q.value!.recommendation!.optionId) : undefined));
const recFirst = computed(() => (q.value ? [...(rec.value ? [rec.value] : []), ...q.value.options.filter((o) => o.id !== rec.value?.id)] : []));
const turns = computed(() => q.value?.turns ?? []);
const sendingAnswer = computed(() => !!q.value && isSending(`answer:${q.value.id}`));
const sendingAsk = computed(() => !!q.value && isSending(`clarify:${q.value.id}`));
// En attente de l'agent : le dernier tour est le nôtre (état du cœur, il survit à un rechargement), ou la demande part.
const lastTurn = computed(() => turns.value[turns.value.length - 1]);
const waiting = computed(() => sendingAsk.value || lastTurn.value?.from === "human");
// Le cœur répond de façon asynchrone et peut ne rien produire : au-delà de 90 s on le dit, et on rouvre le champ.
const stalled = computed(() => !full.value && !sendingAsk.value && lastTurn.value?.from === "human" && lastTurn.value.atMin >= CLARIFY_TIMEOUT_MIN);
const err = ref("");
watch(() => q.value?.id, () => { err.value = ""; });
// Carte orchestrée avec plusieurs questions ouvertes : les choix restent un brouillon, un seul bouton les envoie ensemble (l'orchestrateur ne recadre qu'une fois).
const batch = computed(() => batchMode(!!props.card.orchestrated && can.value.answers, open.value.length));
const sendingBatch = computed(() => isSending("answers"));
const busy = computed(() => sendingAnswer.value || sendingBatch.value);
const pending = computed(() => pendingAnswers(answerDrafts.value, open.value.map((x) => x.id)));
const drafted = computed(() => new Set(pending.value.map((r) => r.question)));
const draft = computed(() => (q.value ? answerDrafts.value[q.value.id] : undefined));
const draftLabel = computed(() => draft.value?.text?.trim() || q.value?.options.find((o) => o.id === draft.value?.optionId)?.label || "");
// Après un choix, on passe à la question suivante sans brouillon (en reprenant par le début) ; s'il n'en reste pas, on reste là.
function nextUndrafted() {
  const n = open.value.length;
  for (let k = 1; k < n; k++) {
    const i = (pos.value + k) % n;
    if (!drafted.value.has(open.value[i]!.id)) { pos.value = i; return; }
  }
}
// Version du cadrage qui a posé la question : dite quand il y a eu recadrage.
const version = computed(() => (q.value?.asAtVersion !== undefined && (q.value.asAtVersion > 1 || (props.card.framing?.version ?? 1) > 1) ? q.value.asAtVersion : undefined));
const outdated = computed(() => version.value !== undefined && props.card.framing !== undefined && version.value < props.card.framing.version);

async function pick(o: CardQuestion["options"][number]) {
  if (!q.value || busy.value) return;
  const cur = q.value;
  err.value = "";
  if (batch.value) {
    // Reprendre l'option déjà choisie retire le brouillon.
    if (draft.value?.optionId === o.id) setAnswerDraft(cur.id, {});
    else { setAnswerDraft(cur.id, { optionId: o.id }); nextUndrafted(); }
    return;
  }
  const r = await answer(cur.id, { optionId: o.id });
  if (!r.ok) { err.value = r.message; toast.add({ title: "Réponse non prise en compte", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  toast.add({ title: full.value ? `Réponse envoyée à ${cur.from}` : "Réponse enregistrée", description: full.value ? o.label : `${o.label} · AIOps recadre la carte avec elle`, color: "success", icon: "i-lucide-send", duration: 5000 });
}
const free = ref("");
watch(() => q.value?.id, () => { free.value = ""; });
async function sendFree() {
  const t = free.value.trim();
  if (!t || !q.value || busy.value) return;
  const cur = q.value;
  err.value = "";
  if (batch.value) { setAnswerDraft(cur.id, { text: t }); free.value = ""; nextUndrafted(); return; }
  const r = await answer(cur.id, { text: t });
  if (!r.ok) { err.value = r.message; toast.add({ title: "Réponse non prise en compte", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  free.value = "";
  toast.add({ title: full.value ? `Réponse envoyée à ${cur.from}` : "Réponse enregistrée", description: t, color: "success", icon: "i-lucide-send", duration: 5000 });
}
async function sendBatch() {
  const rows = pending.value;
  if (!rows.length || sendingBatch.value) return;
  err.value = "";
  const r = await sendAnswers(rows);
  if (!r.ok) { err.value = r.message; toast.add({ title: "Réponses non prises en compte", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  clearAnswerDrafts();
  toast.add({ title: rows.length === 1 ? "1 réponse envoyée à l'orchestrateur" : `${rows.length} réponses envoyées à l'orchestrateur`, color: "success", icon: "i-lucide-send", duration: 5000 });
}
async function sendAsk() {
  const t = ask.value.trim();
  if (!t || !q.value || waiting.value && !stalled.value) return;
  err.value = "";
  const r = await askClarification(q.value.id, t);
  if (!r.ok) { err.value = r.message; toast.add({ title: "Précision non envoyée", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  ask.value = "";
}
function onKey(e: KeyboardEvent) {
  if (!/^[1-9]$/.test(e.key) || e.metaKey || e.ctrlKey || e.altKey) return;
  if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]")) return;
  const o = recFirst.value[Number(e.key) - 1];
  if (o) { e.preventDefault(); pick(o); }
}
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
const optLabel = (x: CardQuestion) => x.answer?.text ?? x.options.find((o) => o.id === x.answer?.optionId)?.label ?? "";
function toggle(id: string) { const s = new Set(openThreads.value); s.has(id) ? s.delete(id) : s.add(id); openThreads.value = s; }
</script>

<template>
  <div class="pane">
    <p v-if="!q" class="clear"><UIcon name="i-lucide-check-check" class="ic ok" />Rien ne t'attend ici. <span v-if="!done.length" class="mute">Aucune question n'a été posée sur cette carte.</span><span v-else-if="reframing" class="mute">AIOps recadre la carte avec ta réponse : Go et Ajuster reviennent avec le recadrage.</span></p>

    <section v-else :key="q.id" class="q" aria-live="polite">
      <div class="stepper">
        <UButton icon="i-lucide-chevron-left" color="neutral" variant="ghost" size="xs" aria-label="Question précédente" :disabled="pos === 0" @click="pos--" />
        <span class="num">Question {{ pos + 1 }} sur {{ open.length }}</span>
        <span v-if="batch && drafted.has(q.id)" class="mark" data-draft-mark>Brouillon</span>
        <UButton icon="i-lucide-chevron-right" color="neutral" variant="ghost" size="xs" aria-label="Question suivante" :disabled="pos >= open.length - 1" @click="pos++" />
        <span v-if="full" class="who"><NuxtLink :to="`/sessions/${q.from}`" class="from mono">{{ q.from }}</NuxtLink> · {{ ago(q.atMin) }}</span>
        <span v-else-if="version !== undefined" class="who" :data-old="outdated || undefined">Question du cadrage v{{ version }}<template v-if="outdated"> (cadrage courant : v{{ card.framing!.version }})</template></span>
      </div>

      <div v-if="batch" class="batch">
        <UButton :label="sendLabel(pending.length)" icon="i-lucide-send" size="lg" class="send" data-send-answers :loading="sendingBatch" :disabled="sendingBatch || !pending.length" @click="sendBatch" />
      </div>

      <p class="text">{{ q.text }}</p>
      <p v-if="q.context" class="ctx">{{ q.context }}</p>

      <div v-if="rec" class="rec">
        <UButton size="lg" icon="i-lucide-sparkles" class="primary" :loading="sendingAnswer" :disabled="busy" :aria-pressed="batch ? draft?.optionId === rec.id : undefined" @click="pick(rec)">
          <span class="ol"><span>{{ rec.label }}</span><span v-if="rec.hint" class="hint">{{ rec.hint }}</span></span>
          <template #trailing><span class="tag">Recommandé</span><UKbd value="1" /></template>
        </UButton>
        <p class="why">{{ q.recommendation!.why }}</p>
      </div>

      <div class="opts" role="group" :aria-label="`Réponses à : ${q.text}`">
        <UButton v-for="(o, i) in recFirst.slice(rec ? 1 : 0)" :key="o.id" color="neutral" variant="outline" size="lg" :disabled="busy" :aria-pressed="batch ? draft?.optionId === o.id : undefined" @click="pick(o)">
          <UKbd>{{ i + (rec ? 2 : 1) }}</UKbd>
          <span class="ol"><span>{{ o.label }}</span><span v-if="o.hint" class="hint">{{ o.hint }}</span><span v-if="o.origin === 'discussion'" class="hint">issue de la discussion</span></span>
        </UButton>
      </div>

      <form class="ask" @submit.prevent="sendFree">
        <UInput v-model="free" icon="i-lucide-pencil-line" placeholder="Ou répondre autrement…" aria-label="Répondre en texte libre" class="grow" :disabled="busy" />
        <UButton type="submit" :label="batch ? 'Garder' : 'Répondre'" color="neutral" variant="ghost" :icon="batch ? 'i-lucide-pencil-line' : 'i-lucide-send'" :disabled="!free.trim() || busy" />
      </form>

      <p v-if="batch && draftLabel" class="draft" data-draft-line><UIcon name="i-lucide-pencil-line" class="ic" /><span class="dt">Brouillon : <b>{{ draftLabel }}</b></span><UButton label="Retirer" size="xs" color="neutral" variant="ghost" :disabled="busy" @click="setAnswerDraft(q.id, {})" /></p>

      <p v-if="busy" class="note" role="status"><UIcon name="i-lucide-loader-circle" class="ic spin" />{{ sendingBatch ? "Envoi des réponses…" : "Envoi de la réponse…" }}</p>
      <p v-else-if="batch" class="note">Tes choix restent en brouillon jusqu'à l'envoi : l'orchestrateur recadre une fois avec toutes tes réponses.</p>
      <p v-else-if="!full" class="note">Sans réponse, la recommandation fait foi. Ta réponse part à AIOps, qui recadre la carte : attends ce recadrage pour trancher.</p>
      <p v-if="err" class="err" role="alert"><UIcon name="i-lucide-circle-alert" class="ic" />{{ err }}</p>

      <div class="clar">
        <ol v-if="turns.length" class="thread" aria-label="Précisions">
          <li v-for="(t, i) in turns" :key="i" :data-from="t.from">
            <span class="by">{{ t.from === "human" ? "Toi" : full ? q.from : "Agent" }}</span>
            <p>{{ t.text }}</p>
          </li>
          <li v-if="waiting && !stalled" class="typing" data-from="agent" role="status"><span class="by">{{ full ? q.from : "Agent" }}</span><p><UIcon name="i-lucide-loader-circle" class="ic spin" />{{ sendingAsk ? "envoi…" : "l'agent répond…" }}</p></li>
          <li v-else-if="stalled" class="typing" data-from="agent" role="status"><span class="by">Agent</span><p>Pas de réponse après 90 s. La demande est journalisée ; tu peux réessayer ou trancher sans.</p></li>
        </ol>
        <form v-if="full || can.clarify" class="ask" @submit.prevent="sendAsk">
          <UInput v-model="ask" icon="i-lucide-message-circle-question-mark" :placeholder="turns.length ? 'Une autre précision…' : 'Demander une précision…'" aria-label="Demander une précision" class="grow" :disabled="waiting && !stalled" />
          <UButton type="submit" label="Demander" color="neutral" variant="ghost" icon="i-lucide-corner-down-left" :disabled="!ask.trim() || (waiting && !stalled)" />
        </form>
        <p v-else class="note">Ce cœur ne répond pas aux demandes de précision : il n'a pas de session de lecture pour cela.</p>
      </div>
    </section>

    <section v-if="lapsed.length" class="done" aria-labelledby="ql">
      <p id="ql" class="tog static">Restées sans réponse ({{ lapsed.length }}) · carte {{ closed ? "close" : "arrêtée" }}</p>
      <ul class="dl"><li v-for="x in lapsed" :key="x.id" class="d"><p class="dq">{{ x.text }}</p><p class="ans"><span class="when">La recommandation faisait foi.</span></p></li></ul>
    </section>

    <section v-if="done.length" class="done" aria-labelledby="qd">
      <button id="qd" type="button" class="tog" :aria-expanded="showDone" @click="showDone = !showDone">
        <UIcon :name="showDone ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="ic" />Répondues ({{ done.length }})
      </button>
      <ul v-if="showDone" class="dl">
        <li v-for="x in done" :key="x.id" class="d">
          <p class="dq">{{ x.text }}</p>
          <p class="ans"><UIcon name="i-lucide-corner-down-right" class="ic" /><b>{{ optLabel(x) }}</b><span class="when">{{ full ? `${x.from} · ` : "" }}{{ ago(x.answer!.atMin) }}</span>
            <UButton v-if="x.turns?.length" :label="`${x.turns.length} échange${x.turns.length > 1 ? 's' : ''}`" size="xs" color="neutral" variant="ghost" :trailing-icon="openThreads.has(x.id) ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" :aria-expanded="openThreads.has(x.id)" @click="toggle(x.id)" /></p>
          <ol v-if="openThreads.has(x.id)" class="thread">
            <li v-for="(t, i) in x.turns" :key="i" :data-from="t.from"><span class="by">{{ t.from === "human" ? "Toi" : full ? x.from : "Agent" }}</span><p>{{ t.text }}</p></li>
          </ol>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 32px; max-width: 780px; }
.ic { width: 15px; height: 15px; flex: none; color: var(--sk-ink3); } .ic.ok { color: var(--sk-ok); width: 18px; height: 18px; }
.spin { animation: sp 1s linear infinite; } @keyframes sp { to { transform: rotate(360deg); } }
.clear { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 8px;font-size: 15px; font-weight: 500; padding: 18px 0; }
.mute { color: var(--sk-ink3); font-weight: 400; font-size: 13.5px; }
.q { display: flex; flex-direction: column; gap: 12px; }
.stepper { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; font-size: 12.5px; color: var(--sk-ink2); margin-left: -6px; }
.stepper .num { padding: 0 4px; }
.mark { font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 99px; color: var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 14%, var(--sk-surface)); }
.batch { display: flex; }
.send { width: 100%; justify-content: center; }
@media (min-width: 640px) { .send { width: auto; } }
.draft { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-ink2); max-width: 560px; }
.draft .dt { min-width: 0; overflow-wrap: anywhere; }
.primary[aria-pressed="true"], .opts :deep([aria-pressed="true"]) { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.who { margin-left: 12px; color: var(--sk-ink3); }
.from { color: var(--sk-accent); text-decoration: none; font-weight: 600; } .from:hover { text-decoration: underline; }
.from:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.text { margin: 4px 0 0; font-size: 19px; line-height: 1.35; font-weight: 600; max-width: 62ch; text-wrap: balance; }
.ctx { margin: 0; font-size: 14px; line-height: 1.55; color: var(--sk-ink2); max-width: 68ch; }
.rec { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; margin-top: 6px; }
.primary { justify-content: flex-start; text-align: left; }
.tag { font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 99px; background: color-mix(in oklab, currentColor 18%, transparent); }
.why { margin: 0; font-size: 13.5px; line-height: 1.5; color: var(--sk-ink2); max-width: 62ch; }
.opts { display: flex; flex-wrap: wrap; gap: 8px; }
.ol { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.25; text-align: left; }
.hint { font-size: 11.5px; opacity: .75; font-weight: 400; }
.clar { display: flex; flex-direction: column; gap: 12px; margin-top: 10px; padding-top: 16px; border-top: 1px solid var(--sk-line); }
.thread { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 8px; }
.thread li { display: flex; flex-direction: column; gap: 2px; max-width: 80%; padding: 8px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); }
.thread li[data-from="human"] { align-self: flex-end; background: color-mix(in oklab, var(--sk-accent) 14%, var(--sk-surface)); }
.thread .by { font-size: 11.5px; color: var(--sk-ink3); font-weight: 600; }
.thread p { margin: 0; font-size: 13.5px; line-height: 1.5; display: flex; align-items: center; gap: 6px; }
.typing p { color: var(--sk-ink3); font-style: italic; }
.note { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--sk-ink3); max-width: 64ch; display: flex; align-items: center; gap: 6px; }
.err { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-bad); }
.who[data-old] { color: var(--sk-warn); }
.tog.static { cursor: default; margin: 0; }
.ask { display: flex; gap: 8px; align-items: center; max-width: 560px; } .grow { flex: 1; }
.done { border-top: 1px solid var(--sk-line); padding-top: 14px; }
.tog { display: flex; align-items: center; gap: 6px; background: none; border: 0; padding: 2px 0; font: 600 13px var(--sk-font-ui); color: var(--sk-ink2); cursor: pointer; }
.tog:hover { color: var(--sk-ink); } .tog:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.dl { margin: 8px 0 0; padding: 0; list-style: none; }
.d { padding: 10px 0; border-top: 1px solid var(--sk-line); display: flex; flex-direction: column; gap: 4px; }
.dq { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.ans { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13.5px; } .when { color: var(--sk-ink3); font-size: 12.5px; }
</style>
