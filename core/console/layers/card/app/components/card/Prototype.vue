<script setup lang="ts">
// A prototype, a page a session wrote, played in a frame of its own. The frame is sandboxed to run its script and nothing else (never
// `allow-same-origin`): it has no cookie, no storage and no access to the gateway or to this page. It draws; it asks nothing of it.
defineProps<{ src: string; title: string }>();
</script>

<template>
  <iframe class="card-prototype" :src="src" :title="title" sandbox="allow-scripts" referrerpolicy="no-referrer" loading="lazy" data-test="card-prototype" />
</template>
