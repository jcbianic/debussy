<script setup lang="ts">
// The captures of a card: a version (a commit of its branch, the newest first, said by its short hash and its date), its keys one click
// or an arrow apart, the configs of the key chosen, and its two sides: side by side, swept (a curtain grabbed on the image and slid over
// both, its place kept from one key to the next) or, between commits, the same key and config of two versions. Each side carries a band of
// its own colour with its ref (the commit or the branch it was taken from). The key and the config stay when the version changes. The
// Director's feedback on a key and config (👍 conform, 👎 adjust, or a text alone) is written here and put in the card's feedback buffer (`buffer`) in one click, what waits there for
// the config shown being given back (`pending`); the bar keeps the walk's tally, the buffer's count and the send button (`count`, `to`, `send`); what was sent is shown,
// not editable; what is missing is said. It is drawn in a BaseViewer (zoom, full
// screen, `v-model:full`, the page's `f`). The configs are walked one after the other (`steps`: the keys in their order, a key's reference config first), then
// « Tout vu », the summary before the review goes (`CaptureSeen`): a feedback goes on to the next config, ← → and the bar's segments, ‹ ›, the keys and the pills go
// anywhere (`go`), ⇧← ⇧→ jump to the previous or next key's reference config (`cardCaptureKeyJump`), « n / N » counts the configs and the review; the bar (`CaptureProgress`) is docked at the foot. The brick pairs the sides and gives the
// commits: this only draws, and adds what waits in the buffer to the mark a proof carries without redoing « the last one counts ».
import type { CardFeedbackItem, CardSeenZone, CardZoneEntry } from "../../utils/cardFeedback";
import type { CardMark, CardProof, CardShelf, CardVersion, CardZone } from "../../utils/cards";
import type { CardStepRow } from "../../utils/cardCaptures";
type Draft = { artifact: number; text: string; files?: File[] };
const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();

const props = withDefaults(defineProps<{ shelf: CardShelf; card: number; pending?: readonly CardFeedbackItem[]; zoneKbds?: readonly string[] }>(), { pending: () => [], zoneKbds: () => [] });   // `zoneKbds`: the keys the console gives the Zone mode where it acts (none: none is drawn)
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
const full = defineModel<boolean>("full", { default: false });   // the viewer's full screen, the page's to hold
const zoom = ref<number>(VIEWER_ZOOM_DEFAULT);   // the viewer's zoom: held here so that a thumbnail can set it
const zoning = defineModel<boolean>("zoning", { default: false });   // the Zone mode, the page's to hold (`z`)
const queue = ref<Record<string, Draft>>({});   // what the Director is writing for each key and config, until it goes to the buffer
const versions = computed(() => [...props.shelf.versions].reverse().filter((v) => v.proofs.length));
const current = computed(() => versions.value.find((v) => v.n === version.value) ?? versions.value[0]);
const other = computed(() => versions.value.find((v) => v.n === against.value && v !== current.value) ?? versions.value.find((v) => v !== current.value));
const keys = computed(() => cardCaptureKeys(current.value?.proofs ?? []));
const open = computed(() => keys.value.find((k) => k.key === key.value) ?? keys.value[0]);
const proof = computed<CardProof | undefined>(() => open.value?.proofs.find((p) => p.config === config.value) ?? open.value?.proofs.find((p) => p.reference) ?? open.value?.proofs[0]);
const before = computed(() => other.value?.proofs.find((p) => p.key === proof.value?.key && p.config === proof.value?.config));
const offer = computed(() => cardCaptureOffer(proof.value, [before.value?.before, before.value?.after].map((shot) => ({ shot }))));   // what the panes offer: a clip has no curtain and no zone (card 507)
const swept = computed(() => !offer.value.sweepWhy);
const shown = computed<Mode>(() => (mode.value === "sweep" && !swept.value) || (mode.value === "commits" && !other.value) ? "side" : mode.value);
const modes = computed(() => [
  { id: "side", label: t("card.captures.sideBySide") },
  { id: "sweep", label: t("card.captures.sweep"), disabled: !swept.value, hint: swept.value ? undefined : offer.value.sweepWhy === "clip" ? t("card.captures.sweepClip") : t("card.captures.sweepWhy") },
  ...(versions.value.length > 1 ? [{ id: "commits", label: t("card.captures.betweenCommits") }] : []),
]);
/** The two panes drawn: the sides of the proof, or, between commits, the chosen side of the other version and of this one. */
const kept = <T extends { pruned?: boolean }>(shot: T | null | undefined) => (shot && !shot.pruned ? shot : null);   // a file pruned away is no image to draw
const panes = computed(() => shown.value === "commits"
  ? [{ ...sides.value[0]!, label: versionLabel(other.value), version: other.value?.n ?? 0, shot: kept(before.value?.[side.value]) }, { ...sides.value[1]!, label: versionLabel(current.value), version: current.value?.n ?? 0, shot: kept(proof.value?.[side.value]) }]
  : sides.value.map((s) => ({ ...s, version: current.value?.n ?? 0, shot: kept(proof.value?.[s.id]) })));

const players = ref<Record<string, HTMLVideoElement | null>>({});   // the video of each pane, given by its presenter
const clips = cardClips(() => (offer.value.clip ? panes.value.flatMap((p) => (players.value[p.id] && p.shot ? [players.value[p.id]!] : [])) : []), () => panes.value.map((p) => p.shot?.id).join());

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
const steps = computed(() => cardCaptureSteps(keys.value));
const seen = ref(false);   // « Tout vu », the step after the last config
const posOf = (p?: CardProof) => Math.max(0, steps.value.findIndex((s) => s.proof === p));
const pos = computed(() => (seen.value ? steps.value.length : posOf(proof.value)));
const just = ref<{ what: string; where: string; moved: boolean } | null>(null);   // what the last feedback was and where it was put, until the next move
/** Goes to a step of the walk: a config, or, past the last, « Tout vu ». */
function go(at: number) {
  settleZone();
  just.value = null;
  zoned.value = 0;
  flash.value = null;
  const to = Math.min(Math.max(at, 0), steps.value.length);
  seen.value = to >= steps.value.length;
  const next = steps.value[to];
  if (next) { key.value = next.key.key; config.value = next.proof.config; }
}
const step = (by: 1 | -1) => go(pos.value + by);
/** Space plays or pauses the clips, anywhere but in a field or on a button (where it keeps its own meaning). */
function space(e: KeyboardEvent) {
  if (e.key !== " " || !offer.value.clip || seen.value || (e.target as HTMLElement).closest("input, textarea, button, select, [contenteditable]")) return;
  e.preventDefault();
  clips.toggle();
}
/** The address names a step (`#shot=…`, from the contract's grid): the version, key and config it says are opened, when they exist. */
onMounted(() => {
  const at = cardShotAt(globalThis.location?.hash ?? "");
  if (!at || !versions.value.some((v) => v.n === at.version)) return;
  version.value = at.version;
  key.value = at.key;
  config.value = at.config;
});
const draftId = (p: CardProof) => `${p.key}|${p.config}`;
const target = (p?: CardProof) => (p?.after ?? p?.before)?.id;
const draft = computed(() => (proof.value && queue.value[draftId(proof.value)]) || { artifact: 0, text: "" });
const seeds = ref<Record<string, string>>({});   // the instant each clip's note started from, until the Director writes over it
const seed = computed(() => (proof.value && seeds.value[draftId(proof.value)]) || "");
const said = computed(() => (seed.value && draft.value.text === seed.value ? "" : draft.value.text.trim()));   // the seed alone is no text
const writable = computed(() => !!draft.value.artifact && !!said.value);   // the text alone; a mark needs only the config
/** Changes the draft of the proof shown: the queue holds a draft for each key and config touched. */
function patch(more: Partial<Draft>) {
  if (more.text !== undefined && more.text !== seed.value && clips.playing.value) clips.toggle();   // writing pauses a clip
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
  emit("buffer", { artifact, type: props.shelf.type, version: current.value?.n ?? 0, quote: `${p.label} · ${cardConfigText(p.config, tongue.value)}`, text: said.value, ...(mark ? { mark } : {}), ...(d.files?.length ? { files: d.files } : {}) });
  const { [draftId(p)]: _done, ...rest } = queue.value;
  queue.value = rest;
  const where = stepWhere(posOf(p));
  if (mark) go(posOf(p) + 1);   // only 👍 and 👎 go on: a text alone, like a zone, leaves the Director on the capture
  just.value = { what: mark === "conform" ? t("card.captures.conform") : mark === "adjust" ? t("card.captures.adjust") : t("card.captures.comment"), where, moved: !!mark };
}
const clipIndex = (id: string) => panes.value.filter((p) => p.shot && players.value[p.id]).findIndex((p) => p.id === id);
/** On a clip the draft follows the instant shown (`cardClipNote`), as the note of a delivered video does. */
watch(() => clips.at.value, (now) => {
  const p = proof.value;
  if (!offer.value.clip || !p || !target(p)) return;
  const next = cardVideoAt(now) ? t("card.whole.at", { at: cardVideoAt(now) }) : "";
  const text = cardClipNote(draft.value.text, seed.value, next);
  if (text === draft.value.text) return;
  seeds.value = { ...seeds.value, [draftId(p)]: next };
  queue.value = { ...queue.value, [draftId(p)]: { ...draft.value, artifact: target(p)!, text } };
});
const ordered = computed(() => (open.value ? cardCaptureSteps([open.value]).map((x) => x.proof) : []));   // the key's configs, the reference first
const configsShown = computed(() => cardConfigsShown(ordered.value, proof.value, 6));
const keyN = computed(() => Math.max(0, keys.value.findIndex((k) => k.key === open.value?.key)) + 1);
const moreOpen = ref(false);
const expectOpen = ref(false);
watch(() => open.value?.key, () => { expectOpen.value = false; moreOpen.value = false; });
const configLabel = (p: CardProof) => t("card.captures.configLabel", { config: cardConfigText(p.config, tongue.value), reference: p === ordered.value[0] ? t("card.captures.referenceMark") : "", state: cardStepSaid(stateOf(p), tongue.value) });
const MARKS = { conform: { icon: "i-lucide-thumbs-up" }, adjust: { icon: "i-lucide-thumbs-down" } } as const;
const markWord = (m: CardMark) => (m === "conform" ? t("card.captures.markConform") : t("card.captures.markAdjust"));
const markHere = (m: CardMark) => (m === "conform" ? t("card.captures.conformHere") : t("card.captures.adjustHere"));
/** What waits in the buffer for a proof of the version shown: its items, on the artifact its draft targets. */
const waiting = (p?: CardProof) => (p ? props.pending.filter((i) => i.type === props.shelf.type && i.version === current.value?.n && i.artifact === target(p)) : []);
const waitingHere = computed(() => waiting(proof.value).filter((i) => !i.zone));   // a zone is told by the list of zones
const wordOf = (mark: CardMark, text: string) => [markWord(mark), text].filter(Boolean).join(" · ");
const stepWhere = (i: number) => { const x = steps.value[i]; return x ? `${x.key.label} · ${cardConfigText(x.proof.config, tongue.value)}` : t("card.captures.thenSeen"); };
const stateOf = (p: CardProof) => cardStepState(p, waiting(p));
const rows = computed<CardStepRow[]>(() => steps.value.map((x, i) => ({ pos: i, key: x.key.key, keyLabel: x.key.label, where: cardConfigText(x.proof.config, tongue.value), state: stateOf(x.proof) })));
const tally = computed(() => cardStepsTally(rows.value.map((r) => r.state)));
const sent = computed(() => sides.value.flatMap((s) => (proof.value?.[s.id]?.comments ?? []).filter((c) => !c.zone).map((c) => ({ ...c, side: s.label }))));
const lastMark = computed(() => Math.max(0, ...sent.value.filter((c) => c.mark).map((c) => c.id)));   // the mark that counts is the last one in the journal's order: the others are replaced

// — Zones (ADR 0033, card 184): traced on an image in zone mode, noted beside it, put in the buffer with Enter, listed under the capture —
const hot = ref<number | null>(null);
const zoneable = computed(() => shown.value !== "sweep" && !offer.value.clip && panes.value.some((p) => p.shot));
const zoneOn = computed(() => zoning.value && zoneable.value);
watch(zoneable, (on) => emit("zoneable", on), { immediate: true });   // the region gives `z` only while the button can be used
const zoneKey = computed(() => (zoneable.value ? props.zoneKbds.join("+") : ""));
const entries = computed(() => cardZones(panes.value.flatMap((p) => (p.shot ? [p.shot] : [])), props.pending, props.shelf.type));
const zd = cardZoneDraft({   // the rules of the draft, written once (a prototype's frame follows them too)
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
// — Thumbnails (B3): a click opens the capture on the zone: its step, side by side, the zoom that gives it about 70 % of the stage, the stage scrolled to centre it, the zone blinking —
const flash = ref<number | null>(null);
const src = (artifact: number) => cardArtifactUrl(props.card, artifact);
const seenZones = computed<CardSeenZone[]>(() => props.pending.flatMap((item, index) => {
  const at = item.zone && item.type === props.shelf.type ? steps.value.findIndex((s) => s.proof.before?.id === item.artifact || s.proof.after?.id === item.artifact) : -1;
  const x = steps.value[at];
  if (!item.zone || !x) return [];
  const side = x.proof.before?.id === item.artifact ? "before" : "after";
  return [{ index, pos: at, src: src(item.artifact), zone: item.zone, where: `${x.key.label} · ${cardConfigText(x.proof.config, tongue.value)}`, place: cardZoneText(item.zone, side, tongue.value), text: item.text }];
}));
/** Shows a zone of the capture on screen: `at` is the step it is on, when « Tout vu » asks. */
async function show(zone: CardZone, find: (e: CardZoneEntry) => boolean, at?: number) {
  if (at !== undefined && (seen.value || at !== pos.value)) go(at);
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
const showSeen = (index: number) => { const z = seenZones.value.find((x) => x.index === index); if (z) void show(z.zone, (e) => e.index === index && e.state === "pending", z.pos); };
watch([zoneOn, shown, version, against, side], settleZone);
</script>

<template>
  <BaseViewer v-model:full="full" v-model:zoom="zoom" class="card-captures" data-test="card-captures" :count="steps.length + 1" :index="pos" @step="step" @keydown="space" @jump="(by) => go(cardCaptureKeyJump(rows, pos, by))">
    <template #bar>
      <template v-if="current && keys.length">
        <BaseSegmented v-if="versions.length > 1" :model-value="String(current.n)" :options="versions.map((v) => ({ id: String(v.n), label: versionLabel(v) }))" :label="t('card.captures.versionLabel')" @update:model-value="version = Number($event)" />
        <BaseSegmented v-model="mode" :options="modes" :label="t('card.captures.mode')" />
        <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-square-dashed" class="card-zone-btn" :aria-pressed="zoneOn" :disabled="!zoneable" :title="zoneable ? t('card.zone.buttonTitle') : offer.clip ? t('card.zone.clipWhy') : shown === 'sweep' ? t('card.zone.buttonWhy') : t('card.captures.notDeposited')" data-test="card-zone" @click="zoning = !zoning">{{ t("card.zone.button") }} <template v-if="zoneable"><kbd v-for="k in zoneKbds" :key="k">{{ k }}</kbd></template></UButton>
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

    <BaseEmpty v-if="!current || !keys.length">{{ t("card.captures.none") }}</BaseEmpty>
    <template v-else>
      <template v-if="!seen">
      <div v-if="open" class="card-captures__id" data-test="card-id">
        <b class="card-captures__name" :title="`${keyN}. ${open.label}`" data-test="card-id-name"><span class="num">{{ keyN }}.</span> {{ open.label }}</b>
        <span class="card-configs" role="group" :aria-label="t('card.captures.configs')">
          <button
            v-for="p in configsShown.shown" :key="p.config" type="button" class="card-config" :aria-pressed="p.config === proof?.config" :data-missing="!(p.before && p.after) || undefined" :data-mark="stateOf(p).mark ?? undefined" :data-pending="waiting(p).length || undefined"
            :aria-label="configLabel(p)" :title="configLabel(p)" :data-test="`card-config-${ordered.indexOf(p)}`" @click="go(posOf(p))"
          ><template v-for="(c, i) in cardConfigIcons(p.config)" :key="i"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /><span v-else class="card-config__text">{{ c.text }}</span></template><span v-if="!p.config" class="card-config__text">{{ cardConfigText(p.config, tongue) }}</span></button>
        </span>
        <span v-if="configsShown.rest.length" class="card-config-more" data-test="card-config-more">
          <UPopover v-model:open="moreOpen" :content="{ side: 'bottom', align: 'start', sideOffset: 6 }">
            <button type="button" class="card-config card-config--more" :aria-expanded="moreOpen" :aria-label="t('card.captures.otherConfigs', { n: configsShown.rest.length })" :title="t('card.captures.otherConfigs', { n: configsShown.rest.length })" data-test="card-config-more-button">+{{ configsShown.rest.length }}</button>
            <template #content>
              <div class="card-config-menu" role="menu">
                <button v-for="p in configsShown.rest" :key="p.config" type="button" role="menuitem" class="card-config-menu__item" :data-mark="stateOf(p).mark ?? undefined" data-test="card-config-rest" @click="moreOpen = false; go(posOf(p))">
                  <template v-for="(c, i) in cardConfigIcons(p.config)" :key="i"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /><span v-else class="card-config__text">{{ c.text }}</span></template>
                  {{ cardConfigText(p.config, tongue) }}<span class="card-config-menu__state">{{ cardStepSaid(stateOf(p), tongue) }}</span>
                </button>
              </div>
            </template>
          </UPopover>
        </span>
        <span v-if="open.expect" class="card-captures__expect" data-test="card-expect">
          <button type="button" class="card-captures__expect-btn" :aria-expanded="expectOpen" :title="`${t('card.captures.expect')} : ${open.expect}`" data-test="card-expect-toggle" @click="expectOpen = !expectOpen"><UIcon name="i-lucide-eye" class="icon-s" /><span class="card-captures__expect-text"><b>{{ t("card.captures.expect") }}</b> : {{ open.expect }}</span></button>
          <p v-if="expectOpen" class="card-captures__expect-full" data-test="card-expect-full">{{ open.expect }}</p>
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
        <BaseComposer surface="capture" :about="`card:${card}`" :model-value="draft.text" :files="draft.files ?? []" mode="form" :placeholder="t('card.captures.note')" data-test="card-note" @update:model-value="patch({ text: $event })" @update:files="patch({ files: $event ?? [] })" @submit="buffer()" />
        <div class="card-feedback__acts" role="group" :aria-label="t('card.captures.acts')" data-test="card-acts">
          <UButton size="sm" color="success" variant="outline" icon="i-lucide-thumbs-up" data-mark="conform" :label="t('card.captures.conform')" :disabled="!target(proof)" data-test="card-mark-conform" @click="buffer('conform')" />
          <UButton size="sm" color="warning" variant="outline" icon="i-lucide-thumbs-down" data-mark="adjust" :label="t('card.captures.adjust')" :disabled="!target(proof)" data-test="card-mark-adjust" @click="buffer('adjust')" />
          <UButton size="sm" color="neutral" variant="outline" :label="t('card.captures.buffer')" :disabled="!writable" data-test="card-buffer-add" @click="buffer()" />
        </div>
        <p class="card-feedback__then" data-test="card-then">{{ t("card.captures.then") }}</p>
        <CardCaptureZoneList :zones="listed" :zone-key="zoneKey || undefined" :hot="hot" :src="src" @show="showEntry" @hot="hot = $event" @amend="(index, text) => emit('amend', index, text)" @discard="(index) => emit('discard', index)" />
      </section>
      </template>
      <CardCaptureSeen v-else :rows="rows" :tally="tally" :zones="pending.filter((i) => i.zone).length" :items="seenZones" @go="go" @zone="showSeen">
        <template #send><CardFeedbackRegion :card="String(card)" shape="seen" /></template>
      </CardCaptureSeen>
      <p v-if="just" class="card-captures__just" role="status" data-test="card-just">{{ t("card.captures.added", just) }} <button v-if="just.moved" type="button" class="card-captures__back" data-test="card-back" @click="go(pos - 1)">{{ t("card.captures.back") }}</button></p>
      <p v-if="zoned" class="card-captures__just" role="status" data-test="card-zone-status">{{ t("card.zone.added", { n: zoned }) }}</p>
      <CardCaptureProgress :rows="rows" :pos="pos" @go="go">
        <template #finish><CardFeedbackRegion :card="String(card)" always /></template>
      </CardCaptureProgress>
    </template>
  </BaseViewer>
</template>
