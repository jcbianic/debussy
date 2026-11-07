<script setup lang="ts">
// Une vraie capture du cœur : dimensions réservées (pas de saut de mise en page), état de chargement, erreur avec lien « Ouvrir l'image ».
// `pinning` : un clic sur l'image rend la position en % de l'image affichée.
// Visionneuse (proposition 2026-11-03-d9) : hors `pinning`, un clic (ou Entrée) ouvre l'image en plein écran à sa taille naturelle ;
// en `pinning`, le clic reste à l'épingle et la visionneuse s'ouvre par la loupe du coin. `gallery` : les captures de la carte
// entre lesquelles ← / → passent dans la visionneuse (absente : l'image seule).
import { pinPercent } from "~/utils/cardView";
import { anchorScroll, clampZoom, fitScale, stepIndex, wheelZoom, ZOOM_MAX, zoomPercent, zoomStep } from "~/utils/proofZoom";

type Shot = { src: string; alt: string };
const props = defineProps<{ src: string; alt: string; ratio: number; pinning?: boolean; stale?: boolean; gallery?: Shot[] }>();
const emit = defineEmits<{ pin: [{ x: number; y: number }] }>();
const state = ref<"loading" | "ready" | "error">("loading");
const box = ref<HTMLElement>();
const img = ref<HTMLImageElement>();
watch(() => props.src, () => { state.value = "loading"; });
// Une image déjà en cache peut être prête avant l'hydratation : on relit son état.
onMounted(() => { if (img.value?.complete) state.value = img.value.naturalWidth > 0 ? "ready" : "error"; });
function onClick(e: MouseEvent) {
  if (!props.pinning || state.value !== "ready" || !box.value) return;
  const r = box.value.getBoundingClientRect();
  const p = pinPercent(e.clientX - r.left, e.clientY - r.top, r.width, r.height);
  if (p) emit("pin", p);
}

// ── Visionneuse
const Z = L.card.zoom;
const open = ref(false);
const shots = computed<Shot[]>(() => (props.gallery?.some((g) => g.src === props.src) ? props.gallery : [{ src: props.src, alt: props.alt }]));
const index = ref(0);
const shot = computed(() => shots.value[index.value] ?? { src: props.src, alt: props.alt });
const many = computed(() => shots.value.length > 1);
const stage = ref<HTMLElement>();
const nat = ref({ w: 0, h: 0 });
const scale = ref(1);
const fit = ref(1);
let first = true;   // la première image ouverte se montre à sa taille naturelle, centrée ; les suivantes gardent zoom et position

function openViewer() {
  if (state.value !== "ready") return;
  index.value = Math.max(0, shots.value.findIndex((g) => g.src === props.src));
  nat.value = { w: 0, h: 0 }; scale.value = 1; first = true;
  open.value = true;
}
function measureFit() {
  const s = stage.value;
  if (s && nat.value.w) fit.value = fitScale(nat.value.w, nat.value.h, s.clientWidth, s.clientHeight);
}
function onViewerLoad(e: Event) {
  const i = e.target as HTMLImageElement;
  nat.value = { w: i.naturalWidth, h: i.naturalHeight };
  measureFit();
  scale.value = clampZoom(scale.value, fit.value);
  if (first) {
    first = false;
    nextTick(() => { const s = stage.value; if (s) s.scrollLeft = Math.max(0, (s.scrollWidth - s.clientWidth) / 2); });
  }
}
// Change l'échelle en gardant sous `px, py` (coordonnées dans la fenêtre ; à défaut son centre) le même point de l'image.
function setScale(next: number, px?: number, py?: number) {
  const s = stage.value, from = scale.value;
  scale.value = clampZoom(next, fit.value);
  if (!s || scale.value === from) return;
  const x = px ?? s.clientWidth / 2, y = py ?? s.clientHeight / 2;
  const left = anchorScroll(s.scrollLeft, x, from, scale.value), top = anchorScroll(s.scrollTop, y, from, scale.value);
  nextTick(() => { s.scrollLeft = left; s.scrollTop = top; });
}
const zoomBy = (dir: number) => setScale(zoomStep(scale.value, dir, fit.value));
const fitNow = () => { measureFit(); setScale(fit.value); };
const actual = () => setScale(1);
function onWheel(e: WheelEvent) {
  const r = stage.value?.getBoundingClientRect();
  setScale(wheelZoom(scale.value, e.deltaY, e.deltaMode, fit.value), r ? e.clientX - r.left : undefined, r ? e.clientY - r.top : undefined);
}
const go = (d: number) => { if (many.value) index.value = stepIndex(index.value, d, shots.value.length); };
function onKey(e: KeyboardEvent) {
  if (e.target instanceof HTMLInputElement) return;
  // Échap ferme ici aussi : sur la fiche, la couche de Reka ne se croit pas la plus haute et l'ignore (vu au navigateur).
  if (e.key === "Escape") { e.preventDefault(); open.value = false; }
  else if (e.key === "ArrowRight" && many.value) { e.preventDefault(); go(1); }
  else if (e.key === "ArrowLeft" && many.value) { e.preventDefault(); go(-1); }
  else if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomBy(1); }
  else if (e.key === "-" || e.key === "_") { e.preventDefault(); zoomBy(-1); }
  else if (e.key === "0") { e.preventDefault(); fitNow(); }
  else if (e.key === "1") { e.preventDefault(); actual(); }
}
// Glisser pour se déplacer dans l'image agrandie.
let drag: { x: number; y: number; left: number; top: number } | null = null;
const dragging = ref(false);
function onDown(e: PointerEvent) {
  const s = stage.value;
  if (!s || e.button !== 0) return;
  drag = { x: e.clientX, y: e.clientY, left: s.scrollLeft, top: s.scrollTop };
  dragging.value = true;
  s.setPointerCapture(e.pointerId);
}
function onMove(e: PointerEvent) {
  const s = stage.value;
  if (!drag || !s) return;
  s.scrollLeft = drag.left - (e.clientX - drag.x);
  s.scrollTop = drag.top - (e.clientY - drag.y);
}
function onUp() { drag = null; dragging.value = false; }
const imgStyle = computed(() => (nat.value.w ? { width: `${nat.value.w * scale.value}px`, height: `${nat.value.h * scale.value}px` } : {}));
</script>

<template>
  <div ref="box" class="pi" :class="{ pinning: pinning && state === 'ready' }" :style="{ aspectRatio: String(ratio) }" @click="onClick">
    <img ref="img" :src="src" :alt="alt" :class="{ hide: state !== 'ready' }" draggable="false" @load="state = 'ready'" @error="state = 'error'" />
    <button v-if="state === 'ready' && !pinning" type="button" class="zoomhit" :aria-label="Z.open(alt)" :title="Z.magnifier" @click.stop="openViewer" />
    <div v-if="state === 'loading'" class="ph" role="status"><span class="sk" aria-hidden="true" /><span class="sr-only">Chargement de l'image</span></div>
    <div v-else-if="state === 'error'" class="ph err" role="alert">
      <UIcon name="i-lucide-image-off" class="ic" />
      <span>L'image n'a pas pu être chargée.</span>
      <a :href="src" target="_blank" rel="noopener" @click.stop>Ouvrir l'image</a>
    </div>
    <div v-if="stale" class="hatch" aria-hidden="true" />
    <slot />
    <button v-if="state === 'ready' && pinning" type="button" class="loupe" :aria-label="Z.open(alt)" :title="Z.magnifier" @click.stop="openViewer">
      <UIcon name="i-lucide-zoom-in" class="ic" />
    </button>

    <UModal v-model:open="open" fullscreen :title="Z.title" :description="shot.alt" @after:enter="measureFit">
      <template #content="{ close }">
        <div class="pv" @keydown="onKey">
          <div class="pv-bar">
            <span class="pv-name">{{ shot.alt }}</span>
            <span v-if="many" class="pv-count">{{ Z.count(index + 1, shots.length) }}</span>
            <span class="pv-gap" />
            <UButton icon="i-lucide-zoom-out" color="neutral" variant="ghost" size="sm" :aria-label="Z.zoomOut" :title="Z.zoomOut" :disabled="scale <= clampZoom(0, fit)" @click="zoomBy(-1)" />
            <UButton :label="zoomPercent(scale)" color="neutral" variant="ghost" size="sm" class="pv-pct" :aria-label="Z.actual" :title="Z.actual" @click="actual" />
            <UButton icon="i-lucide-zoom-in" color="neutral" variant="ghost" size="sm" :aria-label="Z.zoomIn" :title="Z.zoomIn" :disabled="scale >= ZOOM_MAX" @click="zoomBy(1)" />
            <UButton icon="i-lucide-scan" :label="Z.fit" color="neutral" variant="outline" size="sm" :title="Z.fitHint" @click="fitNow" />
            <UButton icon="i-lucide-x" color="neutral" variant="ghost" size="sm" :aria-label="Z.close" :title="Z.close" @click="close()" />
          </div>
          <div ref="stage" class="pv-stage" :class="{ dragging }" @wheel.prevent="onWheel" @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp" @pointercancel="onUp">
            <img :key="shot.src" :src="shot.src" :alt="shot.alt" :style="imgStyle" draggable="false" @load="onViewerLoad" />
          </div>
          <template v-if="many">
            <UButton class="pv-nav prev" icon="i-lucide-chevron-left" color="neutral" variant="solid" :aria-label="Z.prev" :title="Z.prev" @click="go(-1)" />
            <UButton class="pv-nav next" icon="i-lucide-chevron-right" color="neutral" variant="solid" :aria-label="Z.next" :title="Z.next" @click="go(1)" />
          </template>
          <p class="pv-hint">{{ Z.hint(many) }}</p>
        </div>
      </template>
    </UModal>
  </div>
</template>

<style scoped>
.pi { position: relative; width: 100%; overflow: hidden; border-radius: 10px; background: var(--sk-surface); border: 1px solid var(--sk-line); }
.pi img { display: block; width: 100%; height: 100%; object-fit: contain; user-select: none; }
.pi img.hide { visibility: hidden; position: absolute; inset: 0; }
.pi.pinning { cursor: crosshair; outline: 2px dashed var(--sk-accent); outline-offset: 2px; }
.zoomhit { position: absolute; inset: 0; width: 100%; height: 100%; padding: 0; background: none; border: 0; cursor: zoom-in; }
.zoomhit:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; border-radius: 10px; }
.loupe { position: absolute; top: 6px; right: 6px; z-index: 3; width: 30px; height: 30px; display: grid; place-items: center; border-radius: 50%; background: var(--sk-surface); color: var(--sk-ink); border: 1px solid var(--sk-line2); cursor: zoom-in; box-shadow: 0 1px 4px rgb(0 0 0 / .25); }
.loupe:hover { border-color: var(--sk-accent); } .loupe:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.loupe .ic { width: 16px; height: 16px; }
.ph { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; padding: 10px; text-align: center; font-size: 12.5px; color: var(--sk-ink3); }
.ph.err a { color: var(--sk-accent); text-decoration: underline; }
.ic { width: 20px; height: 20px; }
.sk { width: 100%; height: 100%; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, color-mix(in oklab, var(--sk-ink3) 14%, transparent), transparent); background-size: 200% 100%; animation: sh 1.4s linear infinite; }
@keyframes sh { from { background-position: 200% 0; } to { background-position: -200% 0; } }
@media (prefers-reduced-motion: reduce) { .sk { animation: none; } }
.hatch { position: absolute; inset: 0; pointer-events: none; background: repeating-linear-gradient(135deg, color-mix(in oklab, var(--sk-warn) 20%, transparent) 0 6px, transparent 6px 14px); }
.pv { position: relative; display: flex; flex-direction: column; width: 100%; height: 100%; background: var(--sk-sunk); }
.pv-bar { display: flex; align-items: center; gap: 4px 6px; flex-wrap: wrap; padding: 8px 12px; border-bottom: 1px solid var(--sk-line); background: var(--sk-surface); }
.pv-name { font-size: 13.5px; font-weight: 600; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 60ch; }
.pv-count { font-size: 12.5px; color: var(--sk-ink3); } .pv-gap { flex: 1; }
.pv-pct { min-width: 64px; justify-content: center; font-variant-numeric: tabular-nums; }
.pv-stage { flex: 1; min-height: 0; overflow: auto; display: flex; cursor: grab; touch-action: none; overscroll-behavior: contain; }
.pv-stage.dragging { cursor: grabbing; }
.pv-stage img { margin: auto; flex: none; display: block; max-width: none; user-select: none; box-shadow: 0 2px 12px rgb(0 0 0 / .2); background: var(--sk-surface); }
.pv-nav { position: absolute; top: 50%; transform: translateY(-50%); border-radius: 50%; } .pv-nav.prev { left: 12px; } .pv-nav.next { right: 12px; }
.pv-hint { margin: 0; padding: 6px 12px; font-size: 12px; color: var(--sk-ink3); text-align: center; border-top: 1px solid var(--sk-line); background: var(--sk-surface); }
</style>
