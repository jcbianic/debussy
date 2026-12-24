<script setup lang="ts">
// A version's captures: keys, configs of the key chosen (the walk takes those of `choice`, and the one open), and two sides (side by side, swept, or the same key and config of two versions). Feedback goes to the card's buffer (`buffer`) in one click.
// A version of two captures or more opens on its contact sheet (`CaptureSheet`); a tile opens it in large, Escape or « Planche » comes back where it was.
// This only draws, and adds what waits in the buffer to the mark a proof carries without redoing « the last one counts ».
import type { CardFeedbackItem, CardSeenZone, CardZoneEntry } from "../../utils/cardFeedback";
import type { CardMark, CardProof, CardShelf, CardVersion, CardZone } from "../../utils/cards";
import type { CardCaptureStep, CardConfigChoice, CardStepRow } from "../../utils/cardCaptures";
type Draft = { artifact: number; text: string; files?: File[] };
const { t } = useI18n();
const tongue = useTongue();
const { shortTime, shortDay } = useFormat();

const props = withDefaults(defineProps<{ shelf: CardShelf; card: number; pending?: readonly CardFeedbackItem[]; zoneKbds?: readonly string[]; closed?: boolean }>(), { pending: () => [], zoneKbds: () => [] });
const emit = defineEmits<{ buffer: [item: CardFeedbackItem]; amend: [index: number, text: string]; discard: [index: number]; zoneable: [on: boolean] }>();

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
const full = defineModel<boolean>("full", { default: false });
const zoom = ref<number>(VIEWER_ZOOM_DEFAULT);   // held here, not in the viewer, so that a thumbnail can set it
const zoning = defineModel<boolean>("zoning", { default: false });
const choice = defineModel<CardConfigChoice>("choice", { default: () => ({}) });
const queue = ref<Record<string, Draft>>({});
const versions = computed(() => [...props.shelf.versions].reverse().filter((v) => v.proofs.length));
const current = computed(() => versions.value.find((v) => v.n === version.value) ?? versions.value[0]);
/** What the Director said of the version shown, in one line at the head: the verdict closes the review. */
const verdict = computed(() => {
  const d = current.value?.decision, at = { n: current.value?.n, who: d?.actor_name, date: shortDay(d?.at) };
  return d ? { green: d.green, text: d.green ? t("card.captures.verdictOk", at) : t("card.captures.verdictBad", at) } : null;
});
const other = computed(() => versions.value.find((v) => v.n === against.value && v !== current.value) ?? versions.value.find((v) => v !== current.value));
const keys = computed(() => cardCaptureKeys(current.value?.proofs ?? []));
const steps = computed(() => cardCaptureSteps(keys.value));
const split = computed(() => cardConfigSplit(steps.value, choice.value));
const keptProofs = computed(() => new Set(split.value.kept.map((s) => s.proof)));
const screen = computed(() => keys.value.find((k) => k.key === key.value) ?? split.value.kept[0]?.key ?? keys.value[0]);
const proof = computed<CardProof | undefined>(() => screen.value?.proofs.find((p) => p.config === config.value) ?? split.value.kept.find((s) => s.key === screen.value)?.proof ?? screen.value?.proofs.find((p) => p.reference) ?? screen.value?.proofs[0]);
const before = computed(() => other.value?.proofs.find((p) => p.key === proof.value?.key && p.config === proof.value?.config));
const offer = computed(() => cardCaptureOffer(proof.value, [before.value?.before, before.value?.after].map((shot) => ({ shot }))));   // a clip has no curtain and no zone
const swept = computed(() => !offer.value.sweepWhy);
const shown = computed<Mode>(() => (mode.value === "sweep" && !swept.value) || (mode.value === "commits" && !other.value) ? "side" : mode.value);
const modes = computed(() => [
  { id: "side", label: t("card.captures.sideBySide") },
  { id: "sweep", label: t("card.captures.sweep"), disabled: !swept.value, hint: swept.value ? undefined : offer.value.sweepWhy === "clip" ? t("card.captures.sweepClip") : t("card.captures.sweepWhy") },
  ...(versions.value.length > 1 ? [{ id: "commits", label: t("card.captures.betweenCommits") }] : []),
]);
const kept = <T extends { pruned?: boolean }>(shot: T | null | undefined) => (shot && !shot.pruned ? shot : null);
const panes = computed(() => shown.value === "commits"
  ? [{ ...sides.value[0]!, label: versionLabel(other.value), version: other.value?.n ?? 0, shot: kept(before.value?.[side.value]) }, { ...sides.value[1]!, label: versionLabel(current.value), version: current.value?.n ?? 0, shot: kept(proof.value?.[side.value]) }]
  : sides.value.map((s) => ({ ...s, version: current.value?.n ?? 0, shot: kept(proof.value?.[s.id]) })));

const players = ref<Record<string, HTMLVideoElement | null>>({});
const clips = cardClips(() => (offer.value.clip ? panes.value.flatMap((p) => (players.value[p.id] && p.shot ? [players.value[p.id]!] : [])) : []), () => panes.value.map((p) => p.shot?.id).join());

function versionLabel(v?: CardVersion) {
  if (!v) return "";
  return [t("card.versions.version", { n: v.n }), v.commit.slice(0, 7), v.commit_at && shortTime(v.commit_at)].filter(Boolean).join(" · ");
}
const alt = (label: string) => t("card.captures.alt", { key: screen.value?.label, config: cardConfigText(proof.value?.config ?? "", tongue.value), side: label.toLowerCase() });
/** A press puts the curtain where it lands and a drag follows it; a finger drags from the grip only (a tap places, as a click). */
function place(e: MouseEvent) { sweep.value = cardSweepAt(e.clientX, (e.currentTarget as HTMLElement).getBoundingClientRect()); }
function grab(e: PointerEvent) {
  if (e.pointerType === "touch" && !(e.target as HTMLElement).closest(".card-sweep__grip")) return;
  dragging.value = true;
  (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  place(e);
}
function slide(e: PointerEvent) { if (dragging.value) place(e); }
const seen = ref(false);
const opened = ref(false);   // in large, asked for: a version of a single capture is in large with nothing to come back to
const sheetable = computed(() => (current.value?.proofs.length ?? 0) >= 2);
const sheet = computed(() => sheetable.value && !opened.value);
/** The captures of the choice, plus the one open: set aside, it takes its place among them until it is left. */
const walk = computed(() => steps.value.filter((s) => keptProofs.value.has(s.proof) || (!sheet.value && !seen.value && s.proof === proof.value)));
const posOf = (p?: CardProof) => Math.max(0, walk.value.findIndex((s) => s.proof === p));
const pos = computed(() => (seen.value ? walk.value.length : posOf(proof.value)));
const aside = computed(() => !!proof.value && !keptProofs.value.has(proof.value));
type At = { key: string; config: string };
const just = ref<{ what: string; where: string; moved: boolean; back: At } | null>(null);
function leave() {
  settleZone();
  just.value = null;
  zoned.value = 0;
  flash.value = null;
}
/** A capture's address is its key and config, set aside or not: a position of the walk (`go`) is only for what is in it. */
function open(at: At) {
  if (sheet.value) enter();
  leave();
  seen.value = false;
  key.value = at.key;
  config.value = at.config;
}
function go(to: number) {
  const next = walk.value[Math.max(to, 0)];
  if (next) return open({ key: next.key.key, config: next.proof.config });
  leave();
  seen.value = true;
}
const viewer = ref<{ $el: HTMLElement } | null>(null);
const frame = () => viewer.value?.$el;
/** What scrolls under the frame: itself in full screen, else the page or its own scroller. */
const box = (): Element | null => (full.value ? frame()! : cardScroller(frame()!) ?? document.scrollingElement);
let top = 0;
const last = ref<At | null>(null);
/** From the sheet: its place is noted, the frame's top comes back to the screen and it takes the focus. */
function enter() {
  top = box()?.scrollTop ?? 0;
  opened.value = true;
  void nextTick(() => {
    const el = frame();
    if (!el) return;
    if (el.getBoundingClientRect().top < 0) el.scrollIntoView?.({ block: "start" });
    el.focus({ preventScroll: true });
  });
}
/** Back to the sheet at the same place, the last capture seen ringed: the page moves only if its tile is out of the screen. */
async function back() {
  leave();
  if (!seen.value && proof.value) last.value = { key: proof.value.key, config: proof.value.config };
  else { const end = walk.value[walk.value.length - 1]; last.value = end ? { key: end.key.key, config: end.proof.config } : null; }
  seen.value = false;
  opened.value = false;
  await nextTick();
  const by = box();
  if (by) by.scrollTop = top;
  const tile = frame()?.querySelector<HTMLElement>("[data-test=capture-tile][aria-current=true]");
  (tile ?? frame())?.focus({ preventScroll: true });
  tile?.scrollIntoView?.({ block: "nearest" });
}
/** ← → on the sheet: the focus goes from tile to tile, from the last one seen. */
function move(by: 1 | -1) {
  const all = [...(frame()?.querySelectorAll<HTMLElement>("[data-test=capture-tile]") ?? [])];
  const here = all.indexOf(document.activeElement as HTMLElement);
  const to = all[here < 0 ? Math.max(0, all.findIndex((x) => x.getAttribute("aria-current") === "true")) : here + by];
  to?.focus({ preventScroll: true });
  to?.scrollIntoView?.({ block: "nearest" });
}
/** Escape comes back to the sheet, before the frame's own (registered first, hence before mount); a field, a panel or a menu keeps it. */
function escape(e: KeyboardEvent) {
  if (e.key !== "Escape" || e.defaultPrevented || sheet.value || !sheetable.value) return;
  if ((e.target as HTMLElement).closest?.("input, textarea, select, [contenteditable], [role=dialog], [role=menu]")) return;
  e.preventDefault();
  void back();
}
onBeforeMount(() => document.addEventListener("keydown", escape));
onBeforeUnmount(() => document.removeEventListener("keydown", escape));
const step = (by: 1 | -1) => go(pos.value + by);
/** The capture open stays open, set aside or not: the choice changes the walk around it. */
function choose(next: CardConfigChoice) {
  if (proof.value) { key.value = proof.value.key; config.value = proof.value.config; }
  const back = seen.value && cardConfigSplit(steps.value, next).kept.find((s) => !keptProofs.value.has(s.proof));
  choice.value = next;
  if (back) open({ key: back.key.key, config: back.proof.config });   // what comes back was not seen: the walk is not over
}
/** Space plays or pauses the clips anywhere but in a field or on a button, which keep their own meaning. */
function space(e: KeyboardEvent) {
  if (e.key !== " " || !offer.value.clip || sheet.value || seen.value || (e.target as HTMLElement).closest("input, textarea, button, select, [contenteditable]")) return;
  e.preventDefault();
  clips.toggle();
}
onMounted(() => {
  const at = cardShotAt(globalThis.location?.hash ?? "");
  if (!at || !versions.value.some((v) => v.n === at.version)) return;
  version.value = at.version;
  opened.value = true;
  key.value = at.key;
  config.value = at.config;
});
const draftId = (p: CardProof) => `${p.key}|${p.config}`;
const target = (p?: CardProof) => (p?.after ?? p?.before)?.id;
const draft = computed(() => (proof.value && queue.value[draftId(proof.value)]) || { artifact: 0, text: "" });
const seeds = ref<Record<string, string>>({});
const seed = computed(() => (proof.value && seeds.value[draftId(proof.value)]) || "");
const said = computed(() => (seed.value && draft.value.text === seed.value ? "" : draft.value.text.trim()));
const writable = computed(() => !!draft.value.artifact && !!said.value);
function patch(more: Partial<Draft>) {
  if (more.text !== undefined && more.text !== seed.value && clips.playing.value) clips.toggle();
  const p = proof.value;
  const artifact = target(p);
  if (!p || !artifact) return;
  queue.value = { ...queue.value, [draftId(p)]: { ...draft.value, artifact, ...more } };
}
function buffer(mark?: CardMark) {
  const p = proof.value;
  const artifact = target(p);
  if (!p || !artifact || (!mark && !writable.value)) return;
  const d = draft.value;
  emit("buffer", { artifact, type: props.shelf.type, version: current.value?.n ?? 0, quote: `${p.label} · ${cardConfigText(p.config, tongue.value)}`, text: said.value, ...(mark ? { mark } : {}), ...(d.files?.length ? { files: d.files } : {}) });
  const { [draftId(p)]: _done, ...rest } = queue.value;
  queue.value = rest;
  const where = whereOf(p);
  if (mark) go(posOf(p) + 1);   // only 👍 and 👎 go on: a text alone, like a zone, leaves the Director on the capture
  just.value = { what: mark === "conform" ? t("card.captures.conform") : mark === "adjust" ? t("card.captures.adjust") : t("card.captures.comment"), where, moved: !!mark, back: { key: p.key, config: p.config } };
}
const clipIndex = (id: string) => panes.value.filter((p) => p.shot && players.value[p.id]).findIndex((p) => p.id === id);
watch(() => clips.at.value, (now) => {
  const p = proof.value;
  if (!offer.value.clip || !p || !target(p)) return;
  const next = cardVideoAt(now) ? t("card.whole.at", { at: cardVideoAt(now) }) : "";
  const text = cardClipNote(draft.value.text, seed.value, next);
  if (text === draft.value.text) return;
  seeds.value = { ...seeds.value, [draftId(p)]: next };
  queue.value = { ...queue.value, [draftId(p)]: { ...draft.value, artifact: target(p)!, text } };
});
const ordered = computed(() => steps.value.filter((s) => s.key === screen.value).map((s) => s.proof));
/** The pills are the screen's configs looked at, and the one open; « +n », those set aside. */
const pills = computed(() => ordered.value.filter((p) => keptProofs.value.has(p) || p === proof.value));
const rest = computed(() => ordered.value.filter((p) => !pills.value.includes(p)));
const keyN = computed(() => Math.max(0, keys.value.findIndex((k) => k.key === screen.value?.key)) + 1);
const moreOpen = ref(false);
const expectOpen = ref(false);
watch(() => screen.value?.key, () => { expectOpen.value = false; moreOpen.value = false; });
const configLabel = (p: CardProof) => t("card.captures.configLabel", { config: cardConfigText(p.config, tongue.value), reference: p === ordered.value[0] ? t("card.captures.referenceMark") : "", state: cardStepSaid(stateOf(p), tongue.value) });
const MARKS = { conform: { icon: "i-lucide-thumbs-up" }, adjust: { icon: "i-lucide-thumbs-down" } } as const;
const markWord = (m: CardMark) => (m === "conform" ? t("card.captures.markConform") : t("card.captures.markAdjust"));
const markHere = (m: CardMark) => (m === "conform" ? t("card.captures.conformHere") : t("card.captures.adjustHere"));
const waiting = (p?: CardProof) => (p ? props.pending.filter((i) => i.type === props.shelf.type && i.version === current.value?.n && i.artifact === target(p)) : []);
const waitingHere = computed(() => waiting(proof.value).filter((i) => !i.zone));
const wordOf = (mark: CardMark, text: string) => [markWord(mark), text].filter(Boolean).join(" · ");
const whereOf = (p: CardProof) => `${p.label} · ${cardConfigText(p.config, tongue.value)}`;
const stateOf = (p: CardProof) => cardStepState(p, waiting(p));
const rows = computed<CardStepRow[]>(() => walk.value.map((x, i) => ({ pos: i, n: keys.value.indexOf(x.key) + 1, key: x.key.key, keyLabel: x.key.label, where: cardConfigText(x.proof.config, tongue.value), config: x.proof.config, aside: !keptProofs.value.has(x.proof), state: stateOf(x.proof) })));
// Conform, to adjust and unrated count the choice; what waits to be sent counts everything, as all of it leaves with the review.
const tally = computed(() => ({ ...cardStepsTally(rows.value.filter((r) => !r.aside).map((r) => r.state)), pending: cardStepsTally(steps.value.map((s) => stateOf(s.proof))).pending }));
const onShot = (s: CardCaptureStep, artifact: number) => s.proof.before?.id === artifact || s.proof.after?.id === artifact;
/** The feedback waiting on a capture, a zone on either side included. */
const waitingOn = (s: CardCaptureStep) => props.pending.filter((i) => i.type === props.shelf.type && i.version === current.value?.n && onShot(s, i.artifact));
const waits = (s: CardCaptureStep) => waitingOn(s).length > 0;
const tiles = computed(() => walk.value.map((s) => ({
  key: s.key.key, config: s.proof.config, n: keys.value.indexOf(s.key) + 1, label: s.key.label, where: cardConfigText(s.proof.config, tongue.value),
  before: kept(s.proof.before), after: kept(s.proof.after), mark: stateOf(s.proof).mark, waiting: waits(s),
  said: waitingOn(s).some((i) => i.text) || [s.proof.before, s.proof.after].some((x) => x?.comments.some((c) => c.text)),
  last: s.key.key === last.value?.key && s.proof.config === last.value.config,
})));
const absent = computed(() => split.value.absent.map((s) => ({ key: s.key.key, config: s.proof.config, n: keys.value.indexOf(s.key) + 1, label: s.key.label })));
/** The captures set aside that carry a feedback waiting, a zone on either side included. */
const noted = computed(() => split.value.aside.filter(waits).map((s) => ({ key: s.key.key, config: s.proof.config, where: whereOf(s.proof) })));
const sent = computed(() => sides.value.flatMap((s) => (proof.value?.[s.id]?.comments ?? []).filter((c) => !c.zone).map((c) => ({ ...c, side: s.label }))));
const lastMark = computed(() => Math.max(0, ...sent.value.filter((c) => c.mark).map((c) => c.id)));   // the mark that counts is the last one in the journal's order: the others are replaced

const hot = ref<number | null>(null);
const zoneable = computed(() => !props.closed && !sheet.value && shown.value !== "sweep" && !offer.value.clip && panes.value.some((p) => p.shot));
const zoneOn = computed(() => zoning.value && zoneable.value);
watch(zoneable, (on) => emit("zoneable", on), { immediate: true });
const zoneKey = computed(() => (zoneable.value ? props.zoneKbds.join("+") : ""));
const entries = computed(() => cardZones(panes.value.flatMap((p) => (p.shot ? [p.shot] : [])), props.pending, props.shelf.type));
const zd = cardZoneDraft({
  entries: () => entries.value, pending: () => props.pending,
  buffer: (item) => emit("buffer", item), amend: (index, text) => emit("amend", index, text), added: () => { just.value = null; },
});
const { listed, emptyHit, zoned, draftOf, zonesOn } = zd;
const { settle: settleZone, commit: commitZone, drop: dropZone } = zd;
function trace(pane: (typeof panes.value)[number], zone: CardZone) {
  if (!pane.shot) return;
  const p = proof.value!;
  zd.trace({ artifact: pane.shot.id, type: props.shelf.type, version: pane.version, side: pane.shot.side === "before" ? "before" : "after", quote: `${p.label} · ${cardConfigText(p.config, tongue.value)}` }, zone);
}
function reopen(index: number) {
  const item = props.pending[index];
  if (item?.zone && panes.value.some((p) => p.shot?.id === item.artifact)) zd.reopen(index);
}
const flash = ref<number | null>(null);
const src = (artifact: number) => cardArtifactUrl(props.card, artifact);
const seenZones = computed<CardSeenZone[]>(() => props.pending.flatMap((item, index) => {
  const x = item.zone && item.type === props.shelf.type ? steps.value.find((s) => onShot(s, item.artifact)) : undefined;
  if (!item.zone || !x) return [];
  const side = x.proof.before?.id === item.artifact ? "before" : "after";
  return [{ index, key: x.key.key, config: x.proof.config, src: src(item.artifact), zone: item.zone, where: whereOf(x.proof), place: cardZoneText(item.zone, side, tongue.value), text: item.text }];
}));
async function show(zone: CardZone, find: (e: CardZoneEntry) => boolean, at?: At) {
  if (at && (seen.value || at.key !== proof.value?.key || at.config !== proof.value.config)) open(at);
  mode.value = "side";
  zoom.value = cardZoneZoom(zone, VIEWER_ZOOMS);
  flash.value = null;
  await nextTick();
  const entry = listed.value.find(find);
  if (!entry) return;
  flash.value = entry.n;
  const frame = document.querySelector<HTMLElement>(`[data-test=card-shot-${entry.side}] .card-shot__frame`);
  const stage = frame?.closest<HTMLElement>(".card-shot__stage");
  if (!frame || !stage) return;
  const f = frame.getBoundingClientRect(), s = stage.getBoundingClientRect();
  stage.scrollLeft += f.left + (zone.x + zone.w / 2) * f.width - (s.left + stage.clientWidth / 2);
  stage.scrollTop += f.top + (zone.y + zone.h / 2) * f.height - (s.top + stage.clientHeight / 2);
}
const showEntry = (e: CardZoneEntry) => show(e.zone, (x) => x.n === e.n && x.state === e.state);
const showSeen = (index: number) => { const z = seenZones.value.find((x) => x.index === index); if (z) void show(z.zone, (e) => e.index === index && e.state === "pending", z); };
watch([zoneOn, shown, version, against, side], settleZone);
</script>

<template>
  <BaseViewer
    ref="viewer" v-model:full="full" v-model:zoom="zoom" class="card-captures" :data-sheet="sheet || undefined" data-test="card-captures" :zoomable="!sheet" :count="sheet ? 0 : split.kept.length + 1"
    @step="(by) => (sheet ? move(by) : step(by))" @keydown="space" @jump="(by) => (sheet ? move(by) : go(cardCaptureKeyJump(rows, pos, by)))"
  >
    <template v-if="sheetable && !sheet" #start>
      <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-layout-grid" :title="t('card.captures.sheetBack')" data-test="capture-back" @click="back">{{ t("card.captures.sheet") }}</UButton>
    </template>
    <template #count>{{ seen ? (split.aside.length ? t("card.captures.chosenSeen") : t("card.captures.seen")) : t("card.captures.at", { at: keyN, of: keys.length }) }}</template>
    <template #bar>
      <template v-if="current && keys.length">
        <template v-if="sheet">
          <h3 class="card-contact__title">{{ t("card.captures.sheet") }}</h3>
          <span class="card-captures__why num">{{ t("card.captures.sheetCount", { n: rows.length }, rows.length) }}</span>
        </template>
        <CardCaptureChoice :axes="split.axes" :kept="split.kept.length" :aside="split.aside.length" :noted="noted.length" :reference="split.reference" @choose="choose" />
        <BaseSegmented v-if="versions.length > 1" :model-value="String(current.n)" :options="versions.map((v) => ({ id: String(v.n), label: versionLabel(v) }))" :label="t('card.captures.versionLabel')" @update:model-value="version = Number($event)" />
        <span v-if="sheet" class="card-contact__keys"><kbd>←</kbd> <kbd>→</kbd> {{ t("card.captures.sheetKeys") }} · <kbd>↵</kbd> {{ t("card.captures.sheetOpen") }}</span>
        <template v-else>
        <BaseSegmented v-model="mode" :options="modes" :label="t('card.captures.mode')" />
        <UButton v-if="!closed" size="sm" color="neutral" variant="outline" icon="i-lucide-square-dashed" class="card-zone-btn" :aria-pressed="zoneOn" :disabled="!zoneable" :title="zoneable ? t('card.zone.buttonTitle') : offer.clip ? t('card.zone.clipWhy') : shown === 'sweep' ? t('card.zone.buttonWhy') : t('card.captures.notDeposited')" data-test="card-zone" @click="zoning = !zoning">{{ t("card.zone.button") }} <template v-if="zoneable"><kbd v-for="k in zoneKbds" :key="k">{{ k }}</kbd></template></UButton>
        <span v-if="offer.clip" class="card-captures__why" data-test="card-clip-why">{{ t("card.captures.sweepClipShort") }}</span>
        <span v-else-if="shown === 'sweep'" class="card-captures__why" data-test="card-zone-why">{{ t("card.zone.sweepShort") }}</span>
        <span v-else-if="zoneOn" class="card-captures__why" data-test="card-zone-hint">{{ t("card.zone.mode") }}</span>
        <template v-if="shown === 'commits'">
          <BaseSegmented :model-value="String(other?.n)" :options="versions.filter((v) => v !== current).map((v) => ({ id: String(v.n), label: versionLabel(v) }))" :label="t('card.captures.compareTo')" @update:model-value="against = Number($event)" />
          <BaseSegmented v-model="side" :options="sides" :label="t('card.captures.comparedSide')" />
        </template>
        <span v-if="mode === 'sweep' && !swept && !offer.clip" class="card-captures__why" data-test="card-sweep-why">{{ t("card.captures.sweepShort") }}</span>
        </template>
      </template>
    </template>

    <BaseEmpty v-if="!current || !keys.length">{{ t("card.captures.none") }}</BaseEmpty>
    <template v-else>
      <p v-if="verdict" class="card-captures__verdict" :data-green="verdict.green || undefined" data-test="card-captures-verdict"><UIcon :name="verdict.green ? 'i-lucide-check' : 'i-lucide-x'" class="icon-s" /> {{ verdict.text }}</p>
      <template v-if="sheet">
        <CardCaptureSheet :card="card" :tiles="tiles" :absent="absent" @open="open" @all="choose(cardConfigAll(split.axes))" />
        <CardCaptureProgress v-if="!closed" sheet :rows="rows" :pos="0" :tally="tally" :aside="split.aside.length">
          <template #finish><CardFeedbackRegion :card="String(card)" always /></template>
        </CardCaptureProgress>
      </template>
      <template v-else>
        <template v-if="!seen">
        <div v-if="screen" class="card-captures__id" data-test="card-id">
          <b class="card-captures__name" :title="`${keyN}. ${screen.label}`" data-test="card-id-name"><span class="num">{{ keyN }}.</span> {{ screen.label }}</b>
          <span class="card-configs" role="group" :aria-label="t('card.captures.configs')">
            <button
              v-for="p in pills" :key="p.config" type="button" class="card-config" :aria-pressed="p.config === proof?.config" :data-missing="!(p.before && p.after) || undefined" :data-mark="stateOf(p).mark ?? undefined" :data-pending="waiting(p).length || undefined" :data-aside="!keptProofs.has(p) || undefined"
              :aria-label="configLabel(p)" :title="configLabel(p)" :data-test="`card-config-${ordered.indexOf(p)}`" @click="open(p)"
            ><template v-for="(c, i) in cardConfigIcons(p.config)" :key="i"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /><span v-else class="card-config__text">{{ c.text }}</span></template><span v-if="!p.config" class="card-config__text">{{ cardConfigText(p.config, tongue) }}</span></button>
          </span>
          <span v-if="rest.length" class="card-config-more" data-test="card-config-more">
            <UPopover v-model:open="moreOpen" :content="{ side: 'bottom', align: 'start', sideOffset: 6 }">
              <button type="button" class="card-config card-config--more" :aria-expanded="moreOpen" :aria-label="t('card.captures.otherConfigs', { n: rest.length })" :title="t('card.captures.otherConfigs', { n: rest.length })" data-test="card-config-more-button">+{{ rest.length }}</button>
              <template #content>
                <div class="card-config-menu" role="menu">
                  <p class="card-config-menu__why">{{ t("card.captures.otherConfigsWhy") }}</p>
                  <button v-for="p in rest" :key="p.config" type="button" role="menuitem" class="card-config-menu__item" :data-mark="stateOf(p).mark ?? undefined" data-test="card-config-rest" @click="moreOpen = false; open(p)">
                    <template v-for="(c, i) in cardConfigIcons(p.config)" :key="i"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /><span v-else class="card-config__text">{{ c.text }}</span></template>
                    {{ cardConfigText(p.config, tongue) }}<span class="card-config-menu__state">{{ cardStepSaid(stateOf(p), tongue) }}</span>
                  </button>
                </div>
              </template>
            </UPopover>
          </span>
          <span v-if="aside" class="card-thread__pending" data-test="card-aside">{{ t("card.captures.asideMark") }}</span>
          <span v-if="screen.expect" class="card-captures__expect" data-test="card-expect">
            <button type="button" class="card-captures__expect-btn" :aria-expanded="expectOpen" :title="`${t('card.captures.expect')} : ${screen.expect}`" data-test="card-expect-toggle" @click="expectOpen = !expectOpen"><UIcon name="i-lucide-eye" class="icon-s" /><span class="card-captures__expect-text"><b>{{ t("card.captures.expect") }}</b> : {{ screen.expect }}</span></button>
            <p v-if="expectOpen" class="card-captures__expect-full" data-test="card-expect-full">{{ screen.expect }}</p>
          </span>
        </div>

        <div v-if="proof" class="card-shots" :data-mode="shown" data-test="card-shots">
          <figure v-for="s in panes" :key="s.id" class="card-shot" :data-side="s.tone" :data-missing="!s.shot || undefined" :data-test="`card-shot-${s.id}`">
            <figcaption class="card-shot__band" :data-test="`card-band-${s.id}`">
              <b>{{ s.label }}</b>
              <template v-if="s.shot">
                <code>{{ s.shot.ref }}</code>
                <span class="card-shot__origin" data-test="card-origin">
                  <CardArtifactRecipe v-if="s.shot.recipe" :recipe-label="s.shot.recipe_label" :job="s.shot.job" :commit="s.shot.commit" />
                  <template v-else>{{ t("card.captures.byHand") }}</template>
                </span>
              </template>
              <span v-else>{{ t("card.captures.missing") }}</span>
            </figcaption>
            <div v-if="shown === 'side' || shown === 'commits'" class="card-shot__stage">
              <div v-if="s.shot" class="card-shot__frame">
                <CardShotMedia :src="cardArtifactUrl(card, s.shot.id)" :name="s.shot.name" :alt="alt(s.label)" @player="players[s.id] = $event" @toggle="clips.toggle()" />
                <span v-if="clips.ended.value[clipIndex(s.id)] != null" class="card-shot__ended" data-test="card-clip-ended">{{ t("card.captures.clipEnded", { at: cardVideoAt(clips.ended.value[clipIndex(s.id)]!) }) }}</span>
                <CardCaptureZones
                  v-if="!offer.clip"
                  :side="s.shot.side === 'before' ? 'before' : 'after'" :active="zoneOn" :zones="zonesOn(s.shot.id)" :draft="draftOf(s.shot.id)" :hot="hot" :empty="emptyHit" :flash="flash"
                  @trace="(zone) => trace(s, zone)" @open="reopen" @hot="hot = $event" @update:text="zd.write" @commit="commitZone" @cancel="dropZone" @drop="dropZone"
                />
              </div>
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

        <CardClipBar v-if="proof && offer.clip && shown !== 'sweep'" :playing="clips.playing.value" :at="clips.at.value" :length="clips.length.value" :linked="panes.filter((p) => p.shot).length > 1" @toggle="clips.toggle()" @seek="clips.seek" />

        <section v-if="proof" class="card-feedback" data-test="card-feedback">
          <p v-if="proof.mark" class="card-feedback__done" :data-mark="proof.mark" data-test="card-marked"><UIcon :name="MARKS[proof.mark].icon" /> {{ markHere(proof.mark) }}</p>
          <blockquote v-if="sent.length" class="card-comments" data-test="card-comments">
            <p v-for="c in sent" :key="c.id" class="card-line__note" :data-superseded="(c.mark && c.id !== lastMark) || undefined" :title="c.mark && c.id !== lastMark ? t('card.captures.replaced') : undefined"><b>{{ c.actor_name }}</b> · {{ shortTime(c.at) }} · {{ c.side.toLowerCase() }} — <span v-if="c.mark" class="card-line__mark" :data-mark="c.mark"><UIcon :name="MARKS[c.mark].icon" class="icon-s" /> {{ markWord(c.mark) }}</span>{{ c.mark && c.text ? " · " : "" }}{{ c.text }}</p>
          </blockquote>
          <p v-if="waitingHere.length" class="card-feedback__waiting" data-test="card-waiting"><span class="card-thread__pending">{{ t("card.review.pending") }}</span> {{ waitingHere.map((i) => (i.mark ? wordOf(i.mark, i.text) : i.text)).join(" ; ") }}</p>
          <template v-if="!closed">
          <BaseComposer surface="capture" :about="`card:${card}`" :model-value="draft.text" :files="draft.files ?? []" mode="form" :placeholder="t('card.captures.note')" data-test="card-note" @update:model-value="patch({ text: $event })" @update:files="patch({ files: $event ?? [] })" @submit="buffer()" />
          <div class="card-feedback__acts" role="group" :aria-label="t('card.captures.acts')" data-test="card-acts">
            <UButton size="sm" color="success" variant="outline" icon="i-lucide-thumbs-up" data-mark="conform" :label="t('card.captures.conform')" :disabled="!target(proof)" data-test="card-mark-conform" @click="buffer('conform')" />
            <UButton size="sm" color="warning" variant="outline" icon="i-lucide-thumbs-down" data-mark="adjust" :label="t('card.captures.adjust')" :disabled="!target(proof)" data-test="card-mark-adjust" @click="buffer('adjust')" />
            <UButton v-if="writable" size="sm" color="neutral" variant="outline" :label="t('card.captures.buffer')"  data-test="card-buffer-add" @click="buffer()" />
          </div>
          <p class="card-feedback__then" data-test="card-then">{{ t("card.captures.then") }}</p>
          </template>
          <CardCaptureZoneList v-if="!closed || listed.length" :zones="listed" :zone-key="zoneKey || undefined" :hot="hot" :src="src" @show="showEntry" @hot="hot = $event" @amend="(index, text) => emit('amend', index, text)" @discard="(index) => emit('discard', index)" />
        </section>
        </template>
        <CardCaptureSeen v-else :rows="rows" :tally="tally" :zones="pending.filter((i) => i.zone).length" :items="seenZones" :aside="split.aside.length" :noted="noted" @go="go" @zone="showSeen" @open="open" @all="choose(cardConfigAll(split.axes))">
          <template #send><CardFeedbackRegion :card="String(card)" shape="seen" /></template>
        </CardCaptureSeen>
        <p v-if="just" class="card-captures__just" role="status" data-test="card-just">{{ t("card.captures.added", just) }} <button v-if="just.moved" type="button" class="card-captures__back" data-test="card-back" @click="open(just.back)">{{ t("card.captures.back") }}</button></p>
        <p v-if="zoned" class="card-captures__just" role="status" data-test="card-zone-status">{{ t("card.zone.added", { n: zoned }) }}</p>
        <CardCaptureProgress :rows="rows" :pos="pos" :tally="tally" :aside="split.aside.length" :closed="closed" @go="go">
          <template v-if="!closed" #finish><CardFeedbackRegion :card="String(card)" always /></template>
        </CardCaptureProgress>
      </template>
    </template>
  </BaseViewer>
</template>
