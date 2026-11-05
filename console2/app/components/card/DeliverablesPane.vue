<script setup lang="ts">
// L'onglet Livrables (groupe Livraison, `card-deliverables`) : la note de preuve, les fichiers que la session a déposés hors paires avant/après
// et prototype, le rapport d'étude. Lecture seule : une ligne par fichier, qui s'ouvre sur place (image dans la visionneuse ProofImage,
// vidéo lue, .md mis en forme par utils/markdown (nœuds Vue, jamais de v-html ni de HTML du fichier interprété), .txt / .log en texte brut).
// La note s'ouvre d'office : c'est la preuve qu'exige bin/land.
import { h, type FunctionalComponent, type VNodeChild } from "vue";
import type { Deliverable } from "~/composables/card-detail/load";
import type { Block, HeadingLevel, Inline } from "~/utils/markdown";

const props = defineProps<{ files: Deliverable[] }>();
const TEXT_MAX = 200_000;   // au-delà, le texte est coupé à l'écran ; « Ouvrir le fichier » le donne entier
const open = ref<Set<string>>(new Set());
const texts = ref<Record<string, { state: "loading" | "ready" | "error"; body?: string }>>({});
const gallery = computed(() => props.files.filter((f) => f.kind === "image").map((f) => ({ src: f.src, alt: L.card.deliverables.alt(f.name) })));
// Les blocs markdown dessinés en nœuds Vue : la balise vient d'une table fixe (jamais du fichier), le texte est toujours un enfant chaîne,
// donc échappé par Vue.
const HEADING_TAG: Record<HeadingLevel, string> = { 1: "h1", 2: "h2", 3: "h3", 4: "h4", 5: "h5", 6: "h6" };
const inlineNode = (i: Inline): VNodeChild => i.v;
const MdBlocks: FunctionalComponent<{ blocks: Block[] }> = (p) =>
  p.blocks.map((b) => h(b.t === "h" ? HEADING_TAG[b.level] : "p", b.inl.map(inlineNode)));
// Le rendu markdown ne doit jamais casser l'onglet : si l'analyse échoue, on retombe sur le texte brut (null).
const markdownOf = (body: string): Block[] | null => {
  try { return parseMarkdown(body.slice(0, TEXT_MAX)); } catch { return null; }
};
const when = (iso: string) => new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

async function readText(f: Deliverable) {
  if (texts.value[f.src]?.state === "ready" || texts.value[f.src]?.state === "loading") return;
  texts.value = { ...texts.value, [f.src]: { state: "loading" } };
  try {
    const body = await $fetch<string>(f.src, { responseType: "text" });
    texts.value = { ...texts.value, [f.src]: { state: "ready", body: String(body) } };
  } catch {
    texts.value = { ...texts.value, [f.src]: { state: "error" } };
  }
}
function toggle(f: Deliverable) {
  const next = new Set(open.value);
  if (next.has(f.src)) next.delete(f.src);
  else { next.add(f.src); if (f.kind === "text") readText(f); }
  open.value = next;
}
// La note de preuve s'ouvre d'office, côté navigateur seulement (le serveur ne lit pas le fichier, l'hydratation reste juste).
const openNote = () => { const note = props.files.find((f) => f.source === "note"); if (note && !open.value.has(note.src)) toggle(note); };
onMounted(openNote);
watch(() => props.files.find((f) => f.source === "note")?.src, openNote);
</script>

<template>
  <div class="pane">
    <p class="intro">{{ L.card.deliverables.intro }}</p>
    <ul class="files">
      <li v-for="f in files" :key="f.src" :data-open="open.has(f.src) || undefined">
        <button type="button" class="row" :aria-expanded="open.has(f.src)" :aria-controls="`livrable-${f.id}`" @click="toggle(f)">
          <span class="chev" aria-hidden="true">{{ open.has(f.src) ? "▾" : "▸" }}</span>
          <span class="name">{{ f.name }}</span>
          <span class="tag" :data-source="f.source">{{ L.card.deliverables.source[f.source] }}</span>
          <span class="kind">{{ L.card.deliverables.kind[f.kind] }}</span>
          <time class="at" :datetime="f.at">{{ when(f.at) }}</time>
        </button>
        <div v-if="open.has(f.src)" :id="`livrable-${f.id}`" class="body">
          <CardProofImage v-if="f.kind === 'image'" :src="f.src" :alt="L.card.deliverables.alt(f.name)" :ratio="16 / 10" :gallery="gallery" />
          <video v-else-if="f.kind === 'video'" :src="f.src" controls preload="metadata" class="video" />
          <template v-else>
            <p v-if="texts[f.src]?.state === 'loading'" class="muted">{{ L.card.deliverables.loading }}</p>
            <p v-else-if="texts[f.src]?.state === 'error'" class="muted">{{ L.card.deliverables.failed }}</p>
            <template v-else-if="texts[f.src]?.body !== undefined">
              <div v-if="isMarkdown(f.name) && markdownOf(texts[f.src]!.body!)" class="md"><MdBlocks :blocks="markdownOf(texts[f.src]!.body!)!" /></div>
              <pre v-else class="text">{{ texts[f.src]!.body!.slice(0, TEXT_MAX) }}</pre>
              <p v-if="texts[f.src]!.body!.length > TEXT_MAX" class="muted">{{ L.card.deliverables.truncated }}</p>
            </template>
          </template>
          <a class="raw" :href="f.src" target="_blank" rel="noopener">{{ L.card.deliverables.open }}</a>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; }
.intro { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.files { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; border-top: 1px solid var(--sk-line); }
.files li { border-bottom: 1px solid var(--sk-line); }
.row { width: 100%; display: flex; align-items: baseline; gap: 10px; padding: 8px 4px; border: 0; background: none; color: var(--sk-ink); font: inherit; font-size: 13.5px; text-align: left; cursor: pointer; }
.row:hover { background: color-mix(in oklab, var(--sk-sunk) 60%, transparent); }
.row:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.chev { width: 1em; color: var(--sk-ink3); }
.name { flex: 1; min-width: 0; overflow-wrap: anywhere; font-family: var(--sk-font-mono); font-size: 12.5px; }
.tag { font-size: 11.5px; padding: 1px 6px; border-radius: 999px; background: var(--sk-sunk); color: var(--sk-ink2); white-space: nowrap; }
.tag[data-source="note"], .tag[data-source="report"] { color: var(--sk-ink); font-weight: 600; }
.kind, .at { font-size: 12px; color: var(--sk-ink3); white-space: nowrap; }
.body { display: flex; flex-direction: column; gap: 8px; padding: 4px 4px 14px 24px; }
.video { width: 100%; max-width: 720px; border-radius: var(--sk-radius); background: #000; }
.text { margin: 0; max-height: 480px; overflow: auto; padding: 10px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink); font-size: 12.5px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; }
.md { min-width: 0; color: var(--sk-ink); font-size: 14px; line-height: 1.55; overflow-wrap: anywhere; }
.md :deep(h1), .md :deep(h2), .md :deep(h3), .md :deep(h4), .md :deep(h5), .md :deep(h6) { margin: 1.1em 0 0.4em; color: var(--sk-ink); font-weight: 600; line-height: 1.3; }
.md :deep(h1) { font-size: 20px; }
.md :deep(h2) { font-size: 17px; }
.md :deep(h3) { font-size: 15px; }
.md :deep(h4), .md :deep(h5), .md :deep(h6) { font-size: 14px; color: var(--sk-ink2); }
.md :deep(p) { margin: 0 0 0.7em; }
.md > :deep(:first-child) { margin-top: 0; }
.muted { margin: 0; font-size: 13px; color: var(--sk-ink3); }
.raw { align-self: flex-start; font-size: 12.5px; color: var(--sk-accent); }
@media (max-width: 640px) {
  .row { flex-wrap: wrap; }
  .name { flex-basis: calc(100% - 2em); }
  .kind { display: none; }
  .body { padding-left: 4px; }
}
</style>
