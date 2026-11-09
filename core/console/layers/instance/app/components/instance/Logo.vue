<script setup lang="ts">
// The instance's icon (served by the gateway from its folder), or its initial when it has none or the icon does not load.
const props = defineProps<{ src: string | null; initial: string }>();
const broken = ref(false);
watch(() => props.src, () => { broken.value = false; });
</script>

<template>
  <span class="instance-logo" aria-hidden="true">
    <img v-if="src && !broken" :src="src" alt="" data-test="instance-icon" @error="broken = true">
    <b v-else>{{ initial }}</b>
  </span>
</template>
