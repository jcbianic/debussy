<script setup lang="ts">
// A prototype, a page a session wrote, played in a frame of its own. The frame is sandboxed to run its script and nothing else (never
// `allow-same-origin`): it has no cookie, no storage and no access to the gateway or to this page. It draws, and says when its frame
// is on the page or off it, so that the page hears that frame alone.
defineProps<{ src: string; title: string; frozen?: boolean }>();   // `frozen` (the page's Zone mode, ADR 0045 D10): the frame takes no click, no focus, no Tab; it stays on the page, so it is never loaded again
const emit = defineEmits<{ frame: [el: HTMLIFrameElement, mounted: boolean] }>();
const el = useTemplateRef<HTMLIFrameElement>("frame");
onMounted(() => emit("frame", el.value!, true));
onBeforeUnmount(() => emit("frame", el.value!, false));
</script>

<template>
  <iframe ref="frame" class="card-prototype" :src="src" :title="title" sandbox="allow-scripts" :inert="frozen || undefined" referrerpolicy="no-referrer" loading="lazy" data-test="card-prototype" />
</template>
