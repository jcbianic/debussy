<script setup lang="ts">
// A frame to look at images: zoom by steps and, when there are several, a step to the
// previous or the next one. Keys: ← → step, ⇧← ⇧→ jump (a larger step, told to its user as `jump`), + - 0 zoom. It knows nothing of what it shows: the default slot draws the
// stage and is given the zoom (`data-zoom` on the frame sizes every `img` in it), `bar` adds its own controls to the bar. A step is told
// to its user (`step`), who holds which one is shown. With `autofocus` the frame takes the focus on opening, so the arrows work at once.
// Zoom (`v-model:zoom`, one of VIEWER_ZOOMS) is the user's to set too. Full screen (`v-model:full`, local when nobody binds it): the whole frame covers the window (`data-full`) and the document asks the browser for
// its full screen, so what is drawn over the page (the palette, the discussion) stays visible; a browser with no such API (iPhone) leaves the CSS alone, and Escape leaves.

const props = withDefaults(defineProps<{ count?: number; index?: number; autofocus?: boolean; zoom?: number }>(), { count: 0, index: 0, autofocus: false, zoom: undefined });
const emit = defineEmits<{ step: [by: 1 | -1]; jump: [by: 1 | -1]; "update:zoom": [zoom: number] }>();

const full = defineModel<boolean>("full", { default: false });
// The zoom is a model kept here (updated at once, as two presses in a tick must add up) and followed from its binding when there is one.
const zoom = ref<number>(props.zoom ?? VIEWER_ZOOM_DEFAULT);
watch(() => props.zoom, (now) => { if (now !== undefined) zoom.value = now; });
watch(zoom, (now) => { if (now !== props.zoom) emit("update:zoom", now); });
const root = ref<HTMLElement | null>(null);
onMounted(() => { if (props.autofocus) root.value?.focus(); });
// Synchronous, so that the request leaves while the user's gesture is still on.
watch(full, (now) => {
  if (now) {
    document.documentElement.requestFullscreen?.()?.catch(() => {});   // refused: the CSS is enough
    root.value?.focus();   // without it, after `f`, the arrows would not reach the frame
  } else if (document.fullscreenElement) document.exitFullscreen?.()?.catch(() => {});
}, { flush: "sync" });
function onScreen() { if (full.value && !document.fullscreenElement) full.value = false; }
// Full, the frame covers the window: Escape leaves it wherever the focus went (a button redrawn under it, a click on the page's body). In
// the browser's full screen, the browser takes Escape itself.
function onEscape(e: KeyboardEvent) {
  if (e.key !== "Escape" || !full.value || document.fullscreenElement || e.defaultPrevented) return;
  full.value = false;
  e.preventDefault();
}
onMounted(() => { document.addEventListener("fullscreenchange", onScreen); document.addEventListener("keydown", onEscape); });
onBeforeUnmount(() => {
  document.removeEventListener("fullscreenchange", onScreen);
  document.removeEventListener("keydown", onEscape);
  if (document.fullscreenElement) document.exitFullscreen?.()?.catch(() => {});
});
function onKey(e: KeyboardEvent) {
  if ((e.target as HTMLElement).closest("textarea,input")) return;
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    const by = e.key === "ArrowRight" ? 1 : -1;
    if (e.shiftKey) emit("jump", by);
    else emit("step", by);
  }
  else if (e.key === "+" || e.key === "=") zoom.value = viewerZoomed(zoom.value, 1);
  else if (e.key === "-") zoom.value = viewerZoomed(zoom.value, -1);
  else if (e.key === "0") zoom.value = viewerZoomed(zoom.value, 0);
  else return;
  e.preventDefault();
}
</script>

<template>
  <div ref="root" class="viewer" tabindex="0" :data-zoom="zoom" :data-full="full || undefined" data-test="viewer" @keydown="onKey">
    <div class="viewer__bar">
      <template v-if="props.count > 1">
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-left" :aria-label="$t('shell.viewer.previous')" data-test="viewer-prev" @click="emit('step', -1)" />
        <span class="num" data-test="viewer-count">{{ props.index + 1 }} / {{ props.count }}</span>
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-right" :aria-label="$t('shell.viewer.next')" data-test="viewer-next" @click="emit('step', 1)" />
      </template>
      <slot name="bar" />
      <span class="viewer__zoom" role="group" :aria-label="$t('shell.viewer.zoom')">
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-zoom-out" :aria-label="$t('shell.viewer.zoomOut')" :disabled="zoom === VIEWER_ZOOMS[0]" data-test="viewer-zoom-out" @click="zoom = viewerZoomed(zoom, -1)" />
        <button type="button" class="viewer__level num" :aria-label="$t('shell.viewer.zoomReset')" data-test="viewer-zoom-level" @click="zoom = viewerZoomed(zoom, 0)">{{ zoom }} %</button>
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-zoom-in" :aria-label="$t('shell.viewer.zoomIn')" :disabled="zoom === VIEWER_ZOOMS[VIEWER_ZOOMS.length - 1]" data-test="viewer-zoom-in" @click="zoom = viewerZoomed(zoom, 1)" />
      </span>
      <UButton size="xs" color="neutral" variant="ghost" :icon="full ? 'i-lucide-minimize' : 'i-lucide-maximize'" :aria-label="full ? 'Quitter le plein écran (Échap)' : 'Plein écran'" :aria-pressed="full" data-test="viewer-full" @click="full = !full" />
    </div>
    <slot :zoom="zoom" />
  </div>
</template>
