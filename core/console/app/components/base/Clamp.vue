<script setup lang="ts">
// A content of any length held to a fixed height, a fade at its foot where it is cut, and a button that unfolds it. The button
// exists only when the content is longer than the height (measured, and again when the content or the width changes).
const open = ref(false);
const cut = ref(false);
const box = ref<HTMLElement | null>(null);
const inner = ref<HTMLElement | null>(null);
function measure() {
  const el = box.value;
  if (el && !open.value) cut.value = el.scrollHeight > el.clientHeight + 1;
}
onMounted(() => {
  measure();
  if (typeof ResizeObserver === "undefined" || !inner.value) return;
  const watch = new ResizeObserver(measure);
  watch.observe(inner.value);
  onBeforeUnmount(() => watch.disconnect());
});
</script>

<template>
  <div class="clamp" :data-open="open || undefined" :data-cut="(cut && !open) || undefined">
    <div ref="box" class="clamp__box"><div ref="inner"><slot /></div></div>
    <button v-if="cut" type="button" class="clamp__toggle" :aria-expanded="open" data-test="clamp-toggle" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="icon-s" />{{ open ? $t('shell.clamp.less') : $t('shell.clamp.more') }}
    </button>
  </div>
</template>
