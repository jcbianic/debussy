<script setup lang="ts">
// A dag on a card, in its tab (or on its artifact's page). Two modes, by the box the page holds open (`v-model:box`, empty: none).
// Navigation: the head (the tab, the version read, the count by state, « L'agent travaille », « Prochaine prête → »), the status line
// (`aria-live`: the last event, and what became ready between two reads), the follow-up of the last sends, and the DAG in full: both drawings are
// in the page, the graph (`CardDagMap`) and the list by level (`CardDagList`), and the sheet shows one by the width of the zone. The arrows follow the
// links, the box chosen taking the focus so that Enter, on its button, enters it (the page's commands, `useCardDagNav`, which holds the box chosen, `v-model:last`, and what is new, `fresh`).
// A box: the DAG shrunk to a trail with its miniature (`CardDagTrail`), and the box's questions in the rail (`CardDagBox`). The page reads and
// sends and comments; this draws, and keeps the drafts it is given by box (`v-model:drafts`: a draft stays while its question is the same, see `cardDagReconcile`).
import type { CardAnswerDraft, CardBoxDrafts } from "../../utils/cardDrafts";
import type { CardAnswers } from "../../utils/cards";
import type { CardFeedbackItem } from "../../utils/cardFeedback";
import type { CardDagFreshness, CardDagNode } from "../../utils/dag";

const { t } = useI18n();
const tongue = useTongue();
const { zone, hour } = useFormat();
const props = defineProps<{
  nodes: readonly CardDagNode[]; tally: Readonly<Record<string, number>>; deposit: { id: number }; type: string; version: { n: number; at: string }; label: string;
  busy: boolean; failure: string; working?: boolean; shortcut?: boolean; fresh?: Readonly<Record<string, CardDagFreshness>>;
}>();
const emit = defineEmits<{ answer: [a: CardAnswers]; buffer: [item: CardFeedbackItem] }>();
const box = defineModel<string>("box", { default: "" });
const drafts = defineModel<CardBoxDrafts>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });

const open = computed(() => props.nodes.find((n) => n.id === box.value));
const last = defineModel<string>("last", { default: "" });   // the box entered last, or chosen by the arrows: the map marks it, and the next ready one is the one after it
watch(box, (id) => { if (id) last.value = id; }, { immediate: true });
const enter = (id: string) => { last.value = id; box.value = id; };
// Entering a box takes the Director to the top of the dag: the trail is where he looks, not under the card's sticky header (the CSS leaves room for it, `scroll-margin-top`).
watch(box, async (id, was) => { if (id && !was) { await nextTick(); root.value?.scrollIntoView({ block: "start" }); } });
const root = ref<HTMLElement>();
// The box the arrows chose takes the focus, in the graph and in the list (the one the sheet hides has none to give); Enter on it enters, as a click does.
watch(last, async (id) => {
  if (box.value) return;
  await nextTick();
  for (const part of ["box", "row"]) root.value?.querySelector<HTMLElement>(`[data-test="card-dag-${part}-${id}"]`)?.focus();
});
const keyOf = (id: string) => cardDagBoxKey(props.type, id);
const draftsOf = (id: string) => drafts.value[keyOf(id)]?.drafts ?? {};
const boxes = computed(() => props.nodes.map((n) => ({
  id: n.id, label: n.label, state: n.state, level: n.level, needs: n.needs, unblocks: n.unblocks, live: n.progress === "sent" || n.progress === "working",
  sub: cardDagSub(n, props.nodes, cardDagDrafted(draftsOf(n.id)), zone.value, tongue.value), bar: cardDagBar(n, draftsOf(n.id)), comments: n.comments.length, fresh: props.fresh?.[n.id],
})));
const counts = computed(() => cardDagCounts(props.tally, tongue.value));
const next = computed(() => cardDagReady(props.nodes, last.value, 1));
const nextLabel = computed(() => (next.value ? t("card.dag.nextReadyGo") : props.nodes.every((n) => n.state === "done") ? t("card.dag.allDone") : t("card.dag.nothingReady")));

// The drafts of a box follow its questions: read again, the dag loses those of a question that was rewritten.
watch(() => props.nodes, () => {
  const kept = cardDagReconcile(drafts.value, props.type, props.nodes);
  if (JSON.stringify(kept) !== JSON.stringify(drafts.value)) drafts.value = kept;
}, { immediate: true });
function keep(d: Record<string, CardAnswerDraft>) {
  const { [keyOf(box.value)]: before, ...rest } = drafts.value;
  const now = cardDagKeep(before, d, open.value!);
  drafts.value = now ? { ...rest, [keyOf(box.value)]: now } : rest;
}

// The status line: a send just made, or the version just read, and the boxes that became ready.
const event = ref<"" | "sent" | "version">("");
const pending = ref("");   // the box being sent: told once a read shows it sent
const ready = ref<string[]>([]);
watch(() => [props.nodes, props.version.n] as const, ([after, n], [before, was]) => {
  ready.value = cardDagBecameReady(before, after).map((x) => x.label);
  if (pending.value) event.value = "sent";
  else if (n !== was) event.value = "version";
});
watch(() => props.failure, (f) => { if (f) pending.value = ""; });
const status = computed(() => {
  const sent = props.nodes.find((n) => n.id === pending.value);
  if (event.value === "sent" && sent) return cardDagStatus({ sent: { label: sent.label, at: cardDagSentAt(sent, zone.value) }, ready: ready.value }, zone.value, tongue.value);
  return event.value === "version" ? cardDagStatus({ version: props.version, ready: ready.value }, zone.value, tongue.value) : "";
});
const sends = computed(() => props.nodes.filter((n) => n.progress).sort((a, b) => (cardDagSentAt(b, zone.value) > cardDagSentAt(a, zone.value) ? 1 : -1)).slice(0, 3));

function send(answers: { question: string; option: string; note: string }[], closing: string, files: File[]) {
  pending.value = box.value;
  const all = answers.map((a) => ({ artifact: props.deposit.id, ...a }));
  emit("answer", { answers: all, ...(closing ? { closing } : {}), ...(files.length ? { files } : {}) });
}
</script>

<template>
  <div ref="root" class="card-dag" data-test="card-dag">
    <template v-if="open">
      <CardDagTrail :boxes="boxes" :current="open.id" :before="cardDagReady(nodes, open.id, -1)" :after="cardDagReady(nodes, open.id, 1)" @open="enter" @back="box = ''" />
      <CardDagBox
        :key="open.id" v-model:contexts="contexts" :drafts="draftsOf(open.id)" :node="open" :nodes="nodes" :deposit="deposit" :shortcut="shortcut" :busy="busy" :failure="failure"
         @update:drafts="keep" @send="send" @comment="(text, files) => emit('buffer', { artifact: deposit.id, type, version: version.n, box: open!.id, quote: open!.label, text, ...(files.length ? { files } : {}) })"
      />
    </template>
    <template v-else>
      <header class="card-dag__head" data-test="card-dag-head">
        <span class="card-dag__tab">{{ label }}</span>
        <span class="card-dag__ver num">{{ t("card.dag.version", { n: version.n }) }} · {{ hour(version.at) }}</span>
        <ul class="card-dag__count" :aria-label="cardDagCount(tally, tongue)">
          <li v-for="c in counts" :key="c.state"><i :data-state="c.state" aria-hidden="true" />{{ c.text }}</li>
        </ul>
        <span v-if="working" class="card-dag__working" data-test="card-dag-working">{{ t("card.dag.agentWorking") }}</span>
        <UButton class="card-dag__next" size="sm" color="neutral" variant="outline" :label="nextLabel" :disabled="!next" data-test="card-dag-next-ready" @click="enter(next!)" />
      </header>
      <ol v-if="sends.length" class="card-dag__tracks" :aria-label="t('card.dag.tracks')" data-test="card-dag-tracks">
        <li v-for="n in sends" :key="n.id"><b>{{ n.label }}</b><span v-for="s in cardDagTrack(n, zone, tongue)" :key="s.text" :data-on="s.on">{{ s.text }}</span></li>
      </ol>
      <CardDagMap :boxes="boxes" :last="last" @open="enter" @focus="(id) => (last = id)" />
      <CardDagList :boxes="boxes" :last="last" @open="enter" />
    </template>
    <p class="card-dag__status" role="status" aria-live="polite" data-test="card-dag-status">{{ status }}</p>
  </div>
</template>
