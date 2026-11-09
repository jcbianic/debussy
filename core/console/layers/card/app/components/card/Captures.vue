<script setup lang="ts">
// The captures of a card, as its proof plan asks them: a version (the newest first), its keys one click or an arrow apart (each said
// by what to expect of it, and how many of its configs are paired), the configs of the key chosen, and its two sides, side by side or
// stacked (the after over the before, shown alone or blended). Each side carries a band of its own colour with its ref (the commit or
// the branch it was taken from). A capture zooms in and out and is commented, a comment being told to the orchestrator; what is missing
// is said. It goes full screen (the browser's, Escape leaves it) to navigate and compare at the size of the screen. The brick pairs
// the sides: this only draws.
import type { CardComment, CardProof, CardShelf } from "../../utils/cards";

const props = defineProps<{ shelf: CardShelf; card: number; busy: boolean; failure: string }>();
const emit = defineEmits<{ comment: [c: CardComment] }>();

const MODES = [{ id: "side", label: "Côte à côte" }, { id: "overlay", label: "Superposition" }] as const;
const MIXES = [{ id: "before", label: "Avant" }, { id: "blend", label: "Mélange" }, { id: "after", label: "Après" }] as const;
const SIDES = [{ id: "before", label: "Avant", tone: "before" }, { id: "after", label: "Après", tone: "after" }] as const;

const version = ref<number | null>(null);
const key = ref<string | null>(null);
const config = ref<string | null>(null);
const mode = ref<"side" | "overlay">("side");
const mix = ref<"before" | "blend" | "after">("blend");
const zoom = ref<number>(100);
const notes = ref<Record<number, string>>({});
const root = ref<HTMLElement | null>(null);
const full = ref(false);
const onFull = () => { full.value = document.fullscreenElement === root.value; };
onMounted(() => document.addEventListener("fullscreenchange", onFull));
onBeforeUnmount(() => document.removeEventListener("fullscreenchange", onFull));
/** Takes the captures to the whole screen, or gives it back. */
function toggleFull() {
  if (document.fullscreenElement) void document.exitFullscreen();
  else void root.value?.requestFullscreen?.();
}

const versions = computed(() => [...props.shelf.versions].reverse().filter((v) => v.proofs.length));
const current = computed(() => versions.value.find((v) => v.n === version.value) ?? versions.value[0]);
const keys = computed(() => cardCaptureKeys(current.value?.proofs ?? []));
const open = computed(() => keys.value.find((k) => k.key === key.value) ?? keys.value[0]);
const proof = computed<CardProof | undefined>(() => open.value?.proofs.find((p) => p.config === config.value) ?? open.value?.proofs[0]);
const paired = (k: { proofs: readonly CardProof[] }) => cardProofsPaired(k.proofs);

function pick(k: string) { key.value = k; config.value = null; }
function step(by: 1 | -1) {
  const i = keys.value.findIndex((k) => k.key === open.value?.key);
  const next = keys.value[(i + by + keys.value.length) % keys.value.length];
  if (next) pick(next.key);
}
function onKey(e: KeyboardEvent) {
  if ((e.target as HTMLElement).closest("textarea,input")) return;
  if (e.key === "ArrowRight") step(1);
  else if (e.key === "ArrowLeft") step(-1);
  else if (e.key === "+" || e.key === "=") zoom.value = cardZoomed(zoom.value, 1);
  else if (e.key === "-") zoom.value = cardZoomed(zoom.value, -1);
  else if (e.key === "0") zoom.value = cardZoomed(zoom.value, 0);
  else if (e.key === "f") toggleFull();
  else return;
  e.preventDefault();
}
function send(artifact: number) {
  const text = (notes.value[artifact] ?? "").trim();
  if (!text) return;
  emit("comment", { artifact, text });
  notes.value = { ...notes.value, [artifact]: "" };
}
</script>

<template>
  <div ref="root" class="card-captures" tabindex="0" :data-full="full || undefined" data-test="card-captures" @keydown="onKey">
    <BaseEmpty v-if="!current || !keys.length">Aucun plan de preuves n'est encore déposé : l'orchestrateur le dépose avec le Directeur (le manifeste d'un dépôt de captures), puis les captures.</BaseEmpty>
    <template v-else>
      <div class="card-captures__bar">
        <BaseSegmented v-if="versions.length > 1" :model-value="String(current.n)" :options="versions.map((v) => ({ id: String(v.n), label: `Version ${v.n}` }))" label="Version" @update:model-value="version = Number($event); key = null; config = null" />
        <BaseSegmented v-model="mode" :options="MODES" label="Mode d'affichage" />
        <BaseSegmented v-if="mode === 'overlay'" v-model="mix" :options="MIXES" label="Superposition" />
        <span class="card-captures__zoom" role="group" aria-label="Zoom">
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-zoom-out" aria-label="Dézoomer" :disabled="zoom === CARD_ZOOMS[0]" data-test="card-zoom-out" @click="zoom = cardZoomed(zoom, -1)" />
          <button type="button" class="card-captures__level num" aria-label="Zoom à 100 %" data-test="card-zoom-level" @click="zoom = cardZoomed(zoom, 0)">{{ zoom }} %</button>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-zoom-in" aria-label="Zoomer" :disabled="zoom === CARD_ZOOMS[CARD_ZOOMS.length - 1]" data-test="card-zoom-in" @click="zoom = cardZoomed(zoom, 1)" />
        </span>
        <UButton size="xs" color="neutral" variant="outline" :icon="full ? 'i-lucide-minimize' : 'i-lucide-maximize'" :label="full ? 'Quitter le plein écran' : 'Plein écran'" data-test="card-full" @click="toggleFull" />
      </div>

      <nav class="card-captures__keys" aria-label="Clés du plan de preuves">
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-left" aria-label="Clé précédente" data-test="card-key-prev" @click="step(-1)" />
        <button
          v-for="k in keys" :key="k.key" type="button" class="card-key" :aria-pressed="k.key === open?.key" :data-complete="paired(k) === k.proofs.length || undefined" :data-test="`card-key-${k.key}`" @click="pick(k.key)"
        >{{ k.label }} <small class="num">{{ paired(k) }}/{{ k.proofs.length }}</small></button>
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-right" aria-label="Clé suivante" data-test="card-key-next" @click="step(1)" />
      </nav>

      <p v-if="open" class="card-captures__expect" data-test="card-expect"><UIcon name="i-lucide-eye" /> <span><b>À attendre</b> : {{ open.expect }}</span></p>

      <div v-if="open && open.proofs.length > 1" class="card-captures__configs" role="group" aria-label="Configurations">
        <button v-for="(p, i) in open.proofs" :key="p.config" type="button" class="card-config" :aria-pressed="p.config === proof?.config" :data-missing="!(p.before && p.after) || undefined" :data-test="`card-config-${i}`" @click="config = p.config">{{ cardConfigText(p.config) }}</button>
      </div>

      <div v-if="proof" class="card-shots" :data-mode="mode" :data-mix="mix" :data-zoom="zoom" data-test="card-shots">
        <figure v-for="s in SIDES" :key="s.id" class="card-shot" :data-side="s.tone" :data-missing="!proof[s.id] || undefined" :data-test="`card-shot-${s.id}`">
          <figcaption class="card-shot__band" :data-test="`card-band-${s.id}`">
            <b>{{ s.label }}</b>
            <code v-if="proof[s.id]">{{ proof[s.id]!.ref }}</code>
            <span v-else>manque</span>
          </figcaption>
          <div v-if="mode === 'side'" class="card-shot__stage">
            <img v-if="proof[s.id]" :src="cardArtifactUrl(card, proof[s.id]!.id)" :alt="`${open?.label} (${cardConfigText(proof.config)}), ${s.label.toLowerCase()}`">
            <BaseEmpty v-else>Cette capture n'est pas encore déposée.</BaseEmpty>
          </div>
        </figure>
        <div v-if="mode === 'overlay'" class="card-shot__stage card-overlay" data-test="card-overlay">
          <template v-for="s in SIDES" :key="s.id">
            <img v-if="proof[s.id]" :data-side="s.tone" :src="cardArtifactUrl(card, proof[s.id]!.id)" :alt="`${open?.label} (${cardConfigText(proof.config)}), ${s.label.toLowerCase()}`">
          </template>
          <BaseEmpty v-if="!proof.before && !proof.after">Aucune capture n'est encore déposée.</BaseEmpty>
        </div>
      </div>

      <section v-for="s in SIDES.filter((x) => proof?.[x.id])" :key="s.id" class="card-comments" :data-test="`card-comments-${s.id}`">
        <h3>Commentaires · {{ s.label.toLowerCase() }}</h3>
        <blockquote v-for="(c, i) in proof![s.id]!.comments" :key="i" class="card-line__note"><b>{{ c.actor_name }}</b> · {{ shortTime(c.at) }} — {{ c.text }}</blockquote>
        <div class="card-comments__new">
          <UTextarea v-model="notes[proof![s.id]!.id]" class="field-wide" :rows="1" placeholder="Commenter cette capture (dit à l'orchestrateur)" :data-test="`card-comment-${s.id}`" />
          <UButton size="sm" label="Commenter" :disabled="!(notes[proof![s.id]!.id] ?? '').trim()" :loading="busy" :data-test="`card-comment-send-${s.id}`" @click="send(proof![s.id]!.id)" />
        </div>
      </section>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    </template>
  </div>
</template>
