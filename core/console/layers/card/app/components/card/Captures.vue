<script setup lang="ts">
// The captures of a card: a version (a commit of its branch, the newest first, said by its short hash and its date), its keys one click
// or an arrow apart, the configs of the key chosen, and its two sides: side by side, swept (a curtain grabbed on the image and slid over
// both, its place kept from one key to the next) or, between commits, the same key and config of two versions. Each side carries a band of
// its own colour with its ref (the commit or the branch it was taken from). The key and the config stay when the version changes. The
// Director's feedback on a key and config (👍 conform, 👎 adjust, or a text alone) is written here and put in the card's feedback buffer (`buffer`) in one click, what waits there for
// the config shown being given back (`pending`); the footer keeps the version's tally, the buffer's count and the send button (`count`, `to`, `send`); what was sent is shown,
// not editable; what is missing is said. It is drawn in a BaseViewer (zoom, full
// screen, `v-model:full`, the page's `f`; « n / N » and ← → from key to key). The brick pairs the sides and gives the commits: this only draws.
import type { CardFeedbackItem, CardMark, CardProof, CardShelf, CardVersion } from "../../utils/cards";
type Draft = { artifact: number; text: string; files?: File[] };
const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();

const props = withDefaults(defineProps<{ shelf: CardShelf; card: number; count: number; to: string; busy: boolean; failure: string; pending?: readonly CardFeedbackItem[] }>(), { pending: () => [] });
const emit = defineEmits<{ buffer: [item: CardFeedbackItem]; send: [summary: string] }>();

type Mode = "side" | "sweep" | "commits";
const sides = computed(() => [{ id: "before" as const, label: t("card.captures.before"), tone: "before" }, { id: "after" as const, label: t("card.captures.after"), tone: "after" }]);

const version = ref<number | null>(null);
const against = ref<number | null>(null);
const key = ref<string | null>(null);
const config = ref<string | null>(null);
const mode = ref<Mode>("side");
const side = ref<"before" | "after">("after");
const sweep = ref(50);
const dragging = ref(false);
const full = defineModel<boolean>("full", { default: false });   // the viewer's full screen, the page's to hold
const queue = ref<Record<string, Draft>>({});   // what the Director is writing for each key and config, until it goes to the buffer
const versions = computed(() => [...props.shelf.versions].reverse().filter((v) => v.proofs.length));
const current = computed(() => versions.value.find((v) => v.n === version.value) ?? versions.value[0]);
const other = computed(() => versions.value.find((v) => v.n === against.value && v !== current.value) ?? versions.value.find((v) => v !== current.value));
const keys = computed(() => cardCaptureKeys(current.value?.proofs ?? []));
const open = computed(() => keys.value.find((k) => k.key === key.value) ?? keys.value[0]);
const proof = computed<CardProof | undefined>(() => open.value?.proofs.find((p) => p.config === config.value) ?? open.value?.proofs.find((p) => p.reference) ?? open.value?.proofs[0]);
const apart = computed(() => (open.value?.proofs ?? []).filter((p) => p !== reference.value));   // the configs other than the one of reference, put aside
const reference = computed(() => open.value?.proofs.find((p) => p.reference) ?? open.value?.proofs[0]);
const before = computed(() => other.value?.proofs.find((p) => p.key === proof.value?.key && p.config === proof.value?.config));
const swept = computed(() => !!(proof.value?.before && proof.value?.after));
const shown = computed<Mode>(() => (mode.value === "sweep" && !swept.value) || (mode.value === "commits" && !other.value) ? "side" : mode.value);
const modes = computed(() => [
  { id: "side", label: t("card.captures.sideBySide") },
  { id: "sweep", label: t("card.captures.sweep"), disabled: !swept.value, hint: swept.value ? undefined : t("card.captures.sweepWhy") },
  ...(versions.value.length > 1 ? [{ id: "commits", label: t("card.captures.betweenCommits") }] : []),
]);
/** The two panes drawn: the sides of the proof, or, between commits, the chosen side of the other version and of this one. */
const kept = <T extends { pruned?: boolean }>(shot: T | null | undefined) => (shot && !shot.pruned ? shot : null);   // a file pruned away is no image to draw
const panes = computed(() => shown.value === "commits"
  ? [{ ...sides.value[0]!, label: versionLabel(other.value), shot: kept(before.value?.[side.value]) }, { ...sides.value[1]!, label: versionLabel(current.value), shot: kept(proof.value?.[side.value]) }]
  : sides.value.map((s) => ({ ...s, shot: kept(proof.value?.[s.id]) })));
const paired = (k: { proofs: readonly CardProof[] }) => cardProofsPaired(k.proofs);

function versionLabel(v?: CardVersion) {
  if (!v) return "";
  return [t("card.versions.version", { n: v.n }), v.commit.slice(0, 7), v.commit_at && shortTime(v.commit_at)].filter(Boolean).join(" · ");   // a commit declared has no date
}
const alt = (label: string) => t("card.captures.alt", { key: open.value?.label, config: cardConfigText(proof.value?.config ?? "", tongue.value), side: label.toLowerCase() });
/** A press puts the curtain where it lands and a drag follows it. The mouse and the pen press anywhere; a finger drags from the grip only (a tap places, as a click). */
function place(e: MouseEvent) { sweep.value = cardSweepAt(e.clientX, (e.currentTarget as HTMLElement).getBoundingClientRect()); }
function grab(e: PointerEvent) {
  if (e.pointerType === "touch" && !(e.target as HTMLElement).closest(".card-sweep__grip")) return;
  dragging.value = true;
  (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  place(e);
}
function slide(e: PointerEvent) { if (dragging.value) place(e); }
function pick(k: string) { key.value = k; config.value = null; }
function step(by: 1 | -1) {
  const i = keys.value.findIndex((k) => k.key === open.value?.key);
  const next = keys.value[(i + by + keys.value.length) % keys.value.length];
  if (next) pick(next.key);
}
const draftId = (p: CardProof) => `${p.key}|${p.config}`;
const target = (p?: CardProof) => (p?.after ?? p?.before)?.id;
const draft = computed(() => (proof.value && queue.value[draftId(proof.value)]) || { artifact: 0, text: "" });
const writable = computed(() => !!draft.value.artifact && !!draft.value.text.trim());   // the text alone; a mark needs only the config
/** Changes the draft of the proof shown: the queue holds a draft for each key and config touched. */
function patch(more: Partial<Draft>) {
  const p = proof.value;
  const artifact = target(p);
  if (!p || !artifact) return;
  queue.value = { ...queue.value, [draftId(p)]: { ...draft.value, artifact, ...more } };
}
/** The draft of the proof shown put in the buffer with its mark, if any, quoting the key and config it is on; the draft is emptied. */
function buffer(mark?: CardMark) {
  const p = proof.value;
  const artifact = target(p);
  if (!p || !artifact || (!mark && !writable.value)) return;
  const d = draft.value;
  emit("buffer", { artifact, type: props.shelf.type, version: current.value?.n ?? 0, quote: `${p.label} · ${cardConfigText(p.config, tongue.value)}`, text: d.text.trim(), ...(mark ? { mark } : {}), ...(d.files?.length ? { files: d.files } : {}) });
  const { [draftId(p)]: _done, ...rest } = queue.value;
  queue.value = rest;
}
const MARKS = { conform: { icon: "i-lucide-thumbs-up" }, adjust: { icon: "i-lucide-thumbs-down" } } as const;
const markWord = (m: CardMark) => (m === "conform" ? t("card.captures.markConform") : t("card.captures.markAdjust"));
const markHere = (m: CardMark) => (m === "conform" ? t("card.captures.conformHere") : t("card.captures.adjustHere"));
/** What waits in the buffer for a proof of the version shown: its items, on the artifact its draft targets. */
const waiting = (p?: CardProof) => (p ? props.pending.filter((i) => i.type === props.shelf.type && i.version === current.value?.n && i.artifact === target(p)) : []);
const waitingHere = computed(() => waiting(proof.value));
const wordOf = (mark: CardMark, text: string) => [markWord(mark), text].filter(Boolean).join(" · ");
const tally = computed(() => {
  const ok = current.value?.conform ?? 0;
  const adjust = current.value?.adjust ?? 0;
  return t("card.captures.tally", { ok: t("card.captures.tallyOk", { n: ok }), adjust, none: Math.max(0, (current.value?.proofs.length ?? 0) - ok - adjust) });
});
const sent = computed(() => sides.value.flatMap((s) => (proof.value?.[s.id]?.comments ?? []).map((c) => ({ ...c, side: s.label }))));
const lastMark = computed(() => Math.max(0, ...sent.value.filter((c) => c.mark).map((c) => c.id)));   // the mark that counts is the last one in the journal's order: the others are replaced
</script>

<template>
  <BaseViewer v-model:full="full" class="card-captures" data-test="card-captures" :count="keys.length" :index="keys.findIndex((k) => k.key === open?.key)" @step="step">
    <template #bar>
      <template v-if="current && keys.length">
        <BaseSegmented v-if="versions.length > 1" :model-value="String(current.n)" :options="versions.map((v) => ({ id: String(v.n), label: versionLabel(v) }))" :label="t('card.captures.versionLabel')" @update:model-value="version = Number($event)" />
        <BaseSegmented v-model="mode" :options="modes" :label="t('card.captures.mode')" />
        <template v-if="shown === 'commits'">
          <BaseSegmented :model-value="String(other?.n)" :options="versions.filter((v) => v !== current).map((v) => ({ id: String(v.n), label: versionLabel(v) }))" :label="t('card.captures.compareTo')" @update:model-value="against = Number($event)" />
          <BaseSegmented v-model="side" :options="sides" :label="t('card.captures.comparedSide')" />
        </template>
        <span v-if="mode === 'sweep' && !swept" class="card-captures__why" data-test="card-sweep-why">{{ t("card.captures.sweepShort") }}</span>
      </template>
    </template>

    <BaseEmpty v-if="!current || !keys.length">{{ t("card.captures.none") }}</BaseEmpty>
    <template v-else>
      <nav class="card-captures__keys" :aria-label="t('card.captures.keys')">
        <button
          v-for="k in keys" :key="k.key" type="button" class="card-key" :aria-pressed="k.key === open?.key" :data-complete="paired(k) === k.proofs.length || undefined" :data-test="`card-key-${k.key}`" @click="pick(k.key)"
        >{{ k.label }} <small class="num">{{ paired(k) }}/{{ k.proofs.length }}</small></button>
      </nav>

      <p v-if="open?.expect" class="card-captures__expect" data-test="card-expect"><UIcon name="i-lucide-eye" /> <span><b>{{ t("card.captures.expect") }}</b> : {{ open.expect }}</span></p>

      <div v-if="reference && apart.length" class="card-captures__configs" role="group" :aria-label="t('card.captures.configs')">
        <button type="button" class="card-config" :aria-pressed="reference.config === proof?.config" :data-missing="!(reference.before && reference.after) || undefined" :data-mark="reference.mark ?? undefined" :data-pending="waiting(reference).length || undefined" data-test="card-config-0" @click="config = reference.config"><UIcon v-if="reference.mark" :name="MARKS[reference.mark].icon" class="card-config__mark icon-s" />{{ cardConfigText(reference.config, tongue) }}</button>
        <details class="card-captures__apart" :open="proof !== reference || undefined" data-test="card-configs-apart">
          <summary>{{ t("card.captures.otherConfigs", { n: apart.length }) }}</summary>
          <button v-for="(p, i) in apart" :key="p.config" type="button" class="card-config" :aria-pressed="p.config === proof?.config" :data-missing="!(p.before && p.after) || undefined" :data-mark="p.mark ?? undefined" :data-pending="waiting(p).length || undefined" :data-test="`card-config-${i + 1}`" @click="config = p.config"><UIcon v-if="p.mark" :name="MARKS[p.mark].icon" class="card-config__mark icon-s" />{{ cardConfigText(p.config, tongue) }}</button>
        </details>
      </div>

      <div v-if="proof" class="card-shots" :data-mode="shown" data-test="card-shots">
        <figure v-for="s in panes" :key="s.id" class="card-shot" :data-side="s.tone" :data-missing="!s.shot || undefined" :data-test="`card-shot-${s.id}`">
          <figcaption class="card-shot__band" :data-test="`card-band-${s.id}`">
            <b>{{ s.label }}</b>
            <code v-if="s.shot">{{ s.shot.ref }}</code>
            <span v-else>{{ t("card.captures.missing") }}</span>
          </figcaption>
          <div v-if="shown === 'side' || shown === 'commits'" class="card-shot__stage">
            <img v-if="s.shot" :src="cardArtifactUrl(card, s.shot.id)" :alt="alt(s.label)">
            <BaseEmpty v-else>{{ t("card.captures.notDeposited") }}</BaseEmpty>
          </div>
        </figure>
        <div v-if="shown === 'sweep'" class="card-shot__stage card-sweep" data-test="card-sweep">
          <div
            class="card-sweep__frame" :style="{ '--sk-sweep': `${sweep}%` }" data-test="card-sweep-frame"
            @pointerdown="grab" @pointermove="slide" @pointerup="dragging = false" @pointercancel="dragging = false" @click="place"
          >
            <img v-for="s in panes" :key="s.id" :data-side="s.tone" :src="cardArtifactUrl(card, s.shot!.id)" :alt="alt(s.label)" draggable="false">
            <span class="card-sweep__line"><span class="card-sweep__grip" aria-hidden="true" data-test="card-sweep-grip"><UIcon name="i-lucide-chevrons-left-right" /></span></span>
            <input v-model.number="sweep" type="range" min="0" max="100" step="2" class="sr-only" :aria-label="t('card.captures.curtain')" :aria-valuetext="t('card.captures.curtainAt', { n: sweep })" data-test="card-sweep-range">
          </div>
        </div>
      </div>

      <section v-if="proof" class="card-feedback" data-test="card-feedback">
        <p v-if="proof.mark" class="card-feedback__done" :data-mark="proof.mark" data-test="card-marked"><UIcon :name="MARKS[proof.mark].icon" /> {{ markHere(proof.mark) }}</p>
        <blockquote v-if="sent.length" class="card-comments" data-test="card-comments">
          <p v-for="c in sent" :key="c.id" class="card-line__note" :data-superseded="(c.mark && c.id !== lastMark) || undefined" :title="c.mark && c.id !== lastMark ? t('card.captures.replaced') : undefined"><b>{{ c.actor_name }}</b> · {{ shortTime(c.at) }} · {{ c.side.toLowerCase() }} — <span v-if="c.mark" class="card-line__mark" :data-mark="c.mark"><UIcon :name="MARKS[c.mark].icon" class="icon-s" /> {{ markWord(c.mark) }}</span>{{ c.mark && c.text ? " · " : "" }}{{ c.text }}</p>
        </blockquote>
        <p v-if="waitingHere.length" class="card-feedback__waiting" data-test="card-waiting"><span class="card-thread__pending">{{ t("card.review.pending") }}</span> {{ waitingHere.map((i) => (i.mark ? wordOf(i.mark, i.text) : i.text)).join(" ; ") }}</p>
        <BaseComposer surface="capture" :about="`card:${card}`" :model-value="draft.text" :files="draft.files ?? []" mode="form" :placeholder="t('card.captures.note')" data-test="card-note" @update:model-value="patch({ text: $event })" @update:files="patch({ files: $event ?? [] })" @submit="buffer()" />
        <div class="card-feedback__acts" role="group" :aria-label="t('card.captures.acts')" data-test="card-acts">
          <UButton size="sm" color="success" variant="outline" icon="i-lucide-thumbs-up" data-mark="conform" :label="t('card.captures.conform')" :disabled="!target(proof)" data-test="card-mark-conform" @click="buffer('conform')" />
          <UButton size="sm" color="warning" variant="outline" icon="i-lucide-thumbs-down" data-mark="adjust" :label="t('card.captures.adjust')" :disabled="!target(proof)" data-test="card-mark-adjust" @click="buffer('adjust')" />
          <UButton size="sm" color="neutral" variant="outline" :label="t('card.captures.buffer')" :disabled="!writable" data-test="card-buffer-add" @click="buffer()" />
        </div>
      </section>
      <footer class="card-queue" data-test="card-queue">
        <span data-test="card-tally">{{ tally }}</span>
        <span data-test="card-feedback-count">{{ t("card.captures.feedback", { n: count }) }}</span>
        <CardReviewFinish :count="count" :to="to" :sending="busy" :failure="failure" @send="(summary) => emit('send', summary)" />
      </footer>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    </template>
  </BaseViewer>
</template>
