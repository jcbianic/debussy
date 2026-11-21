<script setup lang="ts">
// The captures of a card: a version (a commit of its branch, the newest first, said by its short hash and its date), its keys one click
// or an arrow apart, the configs of the key chosen, and its two sides: side by side, swept (a curtain grabbed on the image and slid over
// both, its place kept from one key to the next) or, between commits, the same key and config of two versions. Each side carries a band of
// its own colour with its ref (the commit or the branch it was taken from). The key and the config stay when the version changes. The
// Director's feedback (validate a key and config, comment a config) is queued (`v-model:queue`: the page keeps it), counted here, and sent as one batch; what was sent is shown,
// not editable; what is missing is said. It is drawn in a BaseViewer (zoom, full
// screen, `v-model:full`, the page's `f`; the focus on opening, « n / N » and ← → from key to key). The brick pairs the sides and gives the commits: this only draws.
import type { CardCaptureDraft as Draft, CardCaptureDrafts, CardComment, CardProof, CardShelf, CardVersion } from "../../utils/cards";
const { shortTime } = useFormat();

const props = defineProps<{ shelf: CardShelf; card: number; busy: boolean; failure: string }>();
const emit = defineEmits<{ comment: [batch: CardComment[]] }>();

type Mode = "side" | "sweep" | "commits";
const SIDES = [{ id: "before", label: "Avant", tone: "before" }, { id: "after", label: "Après", tone: "after" }] as const;

const version = ref<number | null>(null);
const against = ref<number | null>(null);
const key = ref<string | null>(null);
const config = ref<string | null>(null);
const mode = ref<Mode>("side");
const side = ref<"before" | "after">("after");
const sweep = ref(50);
const dragging = ref(false);
const full = defineModel<boolean>("full", { default: false });   // the viewer's full screen, the page's to hold
const queue = defineModel<CardCaptureDrafts>("queue", { default: () => ({}) });   // what the Director queued for each key and config, the page's to keep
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
  { id: "side", label: "Côte à côte" },
  { id: "sweep", label: "Balayage", disabled: !swept.value, hint: swept.value ? undefined : SWEEP_WHY },
  ...(versions.value.length > 1 ? [{ id: "commits", label: "Entre commits" }] : []),
]);
const SWEEP_SHORT = "Balayage indisponible : il manque un côté.";
const SWEEP_WHY = "Le Balayage a besoin des deux côtés : il manque l'avant ou l'après de cette clé et de cette config.";
/** The two panes drawn: the sides of the proof, or, between commits, the chosen side of the other version and of this one. */
const kept = <T extends { pruned?: boolean }>(shot: T | null | undefined) => (shot && !shot.pruned ? shot : null);   // a file pruned away is no image to draw
const panes = computed(() => shown.value === "commits"
  ? [{ ...SIDES[0], label: versionLabel(other.value), shot: kept(before.value?.[side.value]) }, { ...SIDES[1], label: versionLabel(current.value), shot: kept(proof.value?.[side.value]) }]
  : SIDES.map((s) => ({ ...s, shot: kept(proof.value?.[s.id]) })));
const paired = (k: { proofs: readonly CardProof[] }) => cardProofsPaired(k.proofs);

function versionLabel(v?: CardVersion) {
  if (!v) return "";
  return [`Version ${v.n}`, v.commit.slice(0, 7), v.commit_at && shortTime(v.commit_at)].filter(Boolean).join(" · ");   // a commit declared has no date
}
const alt = (label: string) => `${open.value?.label} (${cardConfigText(proof.value?.config ?? "")}), ${label.toLowerCase()}`;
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
const draft = computed(() => (proof.value && queue.value[draftId(proof.value)]) || { artifact: 0, validated: false, text: "" });
const queued = computed(() => Object.values(queue.value).filter((d) => d.validated || d.text.trim()));
/** Changes the draft of the proof shown: the queue holds a draft for each key and config touched. */
function patch(more: Partial<Draft>) {
  const p = proof.value;
  const artifact = target(p);
  if (!p || !artifact) return;
  queue.value = { ...queue.value, [draftId(p)]: { ...draft.value, artifact, ...more } };
}
function send() {
  if (!queued.value.length) return;
  emit("comment", queued.value.map((d) => ({ artifact: d.artifact, text: d.text.trim(), validated: d.validated, ...(d.files?.length ? { files: d.files } : {}) })));
}
// The page sends the batch; the queue empties once it went through, and stays when it was refused.
watch(() => props.busy, (now, was) => { if (was && !now && !props.failure) queue.value = {}; });
const sent = computed(() => SIDES.flatMap((s) => (proof.value?.[s.id]?.comments ?? []).map((c) => ({ ...c, side: s.label }))));
</script>

<template>
  <BaseViewer v-model:full="full" class="card-captures" data-test="card-captures" autofocus :count="keys.length" :index="keys.findIndex((k) => k.key === open?.key)" @step="step">
    <template #bar>
      <template v-if="current && keys.length">
        <BaseSegmented v-if="versions.length > 1" :model-value="String(current.n)" :options="versions.map((v) => ({ id: String(v.n), label: versionLabel(v) }))" label="Version" @update:model-value="version = Number($event)" />
        <BaseSegmented v-model="mode" :options="modes" label="Mode d'affichage" />
        <template v-if="shown === 'commits'">
          <BaseSegmented :model-value="String(other?.n)" :options="versions.filter((v) => v !== current).map((v) => ({ id: String(v.n), label: versionLabel(v) }))" label="Comparer à" @update:model-value="against = Number($event)" />
          <BaseSegmented v-model="side" :options="SIDES" label="Côté comparé" />
        </template>
        <span v-if="mode === 'sweep' && !swept" class="card-captures__why" data-test="card-sweep-why">{{ SWEEP_SHORT }}</span>
      </template>
    </template>

    <BaseEmpty v-if="!current || !keys.length">Aucune capture n'est encore déposée : le handler les dépose une à une (une image, sa clé, sa description, son côté), avec un manifeste.</BaseEmpty>
    <template v-else>
      <nav class="card-captures__keys" aria-label="Clés des captures">
        <button
          v-for="k in keys" :key="k.key" type="button" class="card-key" :aria-pressed="k.key === open?.key" :data-complete="paired(k) === k.proofs.length || undefined" :data-test="`card-key-${k.key}`" @click="pick(k.key)"
        >{{ k.label }} <small class="num">{{ paired(k) }}/{{ k.proofs.length }}</small></button>
      </nav>

      <p v-if="open?.expect" class="card-captures__expect" data-test="card-expect"><UIcon name="i-lucide-eye" /> <span><b>À attendre</b> : {{ open.expect }}</span></p>

      <div v-if="reference && apart.length" class="card-captures__configs" role="group" aria-label="Configurations">
        <button type="button" class="card-config" :aria-pressed="reference.config === proof?.config" :data-missing="!(reference.before && reference.after) || undefined" :data-validated="reference.validated || undefined" data-test="card-config-0" @click="config = reference.config">{{ cardConfigText(reference.config) }}</button>
        <details class="card-captures__apart" :open="proof !== reference || undefined" data-test="card-configs-apart">
          <summary>Autres configs ({{ apart.length }})</summary>
          <button v-for="(p, i) in apart" :key="p.config" type="button" class="card-config" :aria-pressed="p.config === proof?.config" :data-missing="!(p.before && p.after) || undefined" :data-validated="p.validated || undefined" :data-test="`card-config-${i + 1}`" @click="config = p.config">{{ cardConfigText(p.config) }}</button>
        </details>
      </div>

      <div v-if="proof" class="card-shots" :data-mode="shown" data-test="card-shots">
        <figure v-for="s in panes" :key="s.id" class="card-shot" :data-side="s.tone" :data-missing="!s.shot || undefined" :data-test="`card-shot-${s.id}`">
          <figcaption class="card-shot__band" :data-test="`card-band-${s.id}`">
            <b>{{ s.label }}</b>
            <code v-if="s.shot">{{ s.shot.ref }}</code>
            <span v-else>manque</span>
          </figcaption>
          <div v-if="shown === 'side' || shown === 'commits'" class="card-shot__stage">
            <img v-if="s.shot" :src="cardArtifactUrl(card, s.shot.id)" :alt="alt(s.label)">
            <BaseEmpty v-else>Cette capture n'est pas encore déposée.</BaseEmpty>
          </div>
        </figure>
        <div v-if="shown === 'sweep'" class="card-shot__stage card-sweep" data-test="card-sweep">
          <div
            class="card-sweep__frame" :style="{ '--sk-sweep': `${sweep}%` }" data-test="card-sweep-frame"
            @pointerdown="grab" @pointermove="slide" @pointerup="dragging = false" @pointercancel="dragging = false" @click="place"
          >
            <img v-for="s in panes" :key="s.id" :data-side="s.tone" :src="cardArtifactUrl(card, s.shot!.id)" :alt="alt(s.label)" draggable="false">
            <span class="card-sweep__line"><span class="card-sweep__grip" aria-hidden="true" data-test="card-sweep-grip"><UIcon name="i-lucide-chevrons-left-right" /></span></span>
            <input v-model.number="sweep" type="range" min="0" max="100" step="2" class="sr-only" aria-label="Rideau : de l'avant à l'après" :aria-valuetext="`Avant jusqu'à ${sweep} %, après au-delà`" data-test="card-sweep-range">
          </div>
        </div>
      </div>

      <section v-if="proof" class="card-feedback" data-test="card-feedback">
        <p v-if="proof.validated" class="card-feedback__done" data-test="card-validated"><UIcon name="i-lucide-check" /> Validée à ce commit</p>
        <blockquote v-if="sent.length" class="card-comments" data-test="card-comments">
          <p v-for="(c, i) in sent" :key="i" class="card-line__note"><b>{{ c.actor_name }}</b> · {{ shortTime(c.at) }} · {{ c.side.toLowerCase() }} — {{ c.validated ? "validée" : "" }}{{ c.validated && c.text ? " · " : "" }}{{ c.text }}</p>
        </blockquote>
        <div class="card-comments__new">
          <BaseComposer surface="capture" :about="`card:${card}`" :model-value="draft.text" :files="draft.files ?? []" mode="form" placeholder="Commenter cette config (dit au handler)" data-test="card-note" @update:model-value="patch({ text: $event })" @update:files="patch({ files: $event ?? [] })" @submit="queued.length && !busy && send()" />
          <UButton size="sm" :label="draft.validated ? 'Validée (retirer)' : 'Valider'" :variant="draft.validated ? 'solid' : 'outline'" :aria-pressed="draft.validated" :disabled="!target(proof)" data-test="card-validate" @click="patch({ validated: !draft.validated })" />
        </div>
      </section>
      <footer class="card-queue" data-test="card-queue">
        <span data-test="card-validated-count">Validées {{ current?.validated ?? 0 }} / {{ current?.proofs.length ?? 0 }}</span>
        <span data-test="card-feedback-count">{{ queued.length }} retour{{ queued.length > 1 ? "s" : "" }} en file</span>
        <UButton size="sm" :label="`Envoyer (${queued.length})`" :disabled="!queued.length" :loading="busy" data-test="card-feedback-send" @click="send" />
      </footer>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    </template>
  </BaseViewer>
</template>
