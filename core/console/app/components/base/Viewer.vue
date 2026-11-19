<script setup lang="ts">
// A frame to look at images: zoom by steps and, when there are several, a step to the
// previous or the next one. Keys: ← → step, + - 0 zoom. It knows nothing of what it shows: the default slot draws the
// stage and is given the zoom (`data-zoom` on the frame sizes every `img` in it), `bar` adds its own controls to the bar. A step is told
// to its user (`step`), who holds which one is shown. With `autofocus` the frame takes the focus on opening, so the arrows work at once.

const props = withDefaults(defineProps<{ count?: number; index?: number; autofocus?: boolean }>(), { count: 0, index: 0, autofocus: false });
const emit = defineEmits<{ step: [by: 1 | -1] }>();

const zoom = ref<number>(VIEWER_ZOOMS[0]);
const root = ref<HTMLElement | null>(null);
onMounted(() => { if (props.autofocus) root.value?.focus(); });
function onKey(e: KeyboardEvent) {
  if ((e.target as HTMLElement).closest("textarea,input")) return;
  if (e.key === "ArrowRight") emit("step", 1);
  else if (e.key === "ArrowLeft") emit("step", -1);
  else if (e.key === "+" || e.key === "=") zoom.value = viewerZoomed(zoom.value, 1);
  else if (e.key === "-") zoom.value = viewerZoomed(zoom.value, -1);
  else if (e.key === "0") zoom.value = viewerZoomed(zoom.value, 0);
  else return;
  e.preventDefault();
}
</script>

<template>
  <div ref="root" class="viewer" tabindex="0" :data-zoom="zoom" data-test="viewer" @keydown="onKey">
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
    </div>
    <slot :zoom="zoom" />
  </div>
</template>
