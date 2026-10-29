<script setup lang="ts">
// Une vraie capture du cœur : dimensions réservées (pas de saut de mise en page), état de chargement, erreur avec lien « Ouvrir l'image ».
// `pinning` : un clic sur l'image rend la position en % de l'image affichée.
import { pinPercent } from "~/utils/cardView";

const props = defineProps<{ src: string; alt: string; ratio: number; pinning?: boolean; stale?: boolean }>();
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
</script>

<template>
  <div ref="box" class="pi" :class="{ pinning: pinning && state === 'ready' }" :style="{ aspectRatio: String(ratio) }" @click="onClick">
    <img ref="img" :src="src" :alt="alt" :class="{ hide: state !== 'ready' }" draggable="false" @load="state = 'ready'" @error="state = 'error'" />
    <div v-if="state === 'loading'" class="ph" role="status"><span class="sk" aria-hidden="true" /><span class="sr-only">Chargement de l'image</span></div>
    <div v-else-if="state === 'error'" class="ph err" role="alert">
      <UIcon name="i-lucide-image-off" class="ic" />
      <span>L'image n'a pas pu être chargée.</span>
      <a :href="src" target="_blank" rel="noopener" @click.stop>Ouvrir l'image</a>
    </div>
    <div v-if="stale" class="hatch" aria-hidden="true" />
    <slot />
  </div>
</template>

<style scoped>
.pi { position: relative; width: 100%; overflow: hidden; border-radius: 10px; background: var(--sk-surface); border: 1px solid var(--sk-line); }
.pi img { display: block; width: 100%; height: 100%; object-fit: contain; user-select: none; }
.pi img.hide { visibility: hidden; position: absolute; inset: 0; }
.pi.pinning { cursor: crosshair; outline: 2px dashed var(--sk-accent); outline-offset: 2px; }
.ph { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; padding: 10px; text-align: center; font-size: 12.5px; color: var(--sk-ink3); }
.ph.err a { color: var(--sk-accent); text-decoration: underline; }
.ic { width: 20px; height: 20px; }
.sk { width: 100%; height: 100%; position: absolute; inset: 0; background: linear-gradient(90deg, transparent, color-mix(in oklab, var(--sk-ink3) 14%, transparent), transparent); background-size: 200% 100%; animation: sh 1.4s linear infinite; }
@keyframes sh { from { background-position: 200% 0; } to { background-position: -200% 0; } }
@media (prefers-reduced-motion: reduce) { .sk { animation: none; } }
.hatch { position: absolute; inset: 0; pointer-events: none; background: repeating-linear-gradient(135deg, color-mix(in oklab, var(--sk-warn) 20%, transparent) 0 6px, transparent 6px 14px); }
</style>
