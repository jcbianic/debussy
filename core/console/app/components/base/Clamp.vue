<script setup lang="ts">
// `whole` unfolds it all and takes the button away, for a moment the reader must see every line (a confirmation under it).
const props = defineProps<{ whole?: boolean }>();
const open = ref(false);
const cut = ref(false);
const box = ref<HTMLElement | null>(null);
const inner = ref<HTMLElement | null>(null);
function measure() {
  const el = box.value;
  if (el && !open.value && !props.whole) cut.value = el.scrollHeight > el.clientHeight + 1;
}
// Its height changes with `whole` but not its content's: the observer says nothing.
watch(() => props.whole, measure, { flush: "post" });
onMounted(() => {
  measure();
  if (typeof ResizeObserver === "undefined" || !inner.value) return;
  const watch = new ResizeObserver(measure);
  watch.observe(inner.value);
  onBeforeUnmount(() => watch.disconnect());
});
</script>

<template>
  <div class="clamp" :data-open="open || whole || undefined" :data-cut="(cut && !open && !whole) || undefined">
    <div ref="box" class="clamp__box"><div ref="inner"><slot /></div></div>
    <button v-if="cut && !whole" type="button" class="clamp__toggle" :aria-expanded="open" data-test="clamp-toggle" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="icon-s" />{{ open ? $t('shell.clamp.less') : $t('shell.clamp.more') }}
    </button>
  </div>
</template>
