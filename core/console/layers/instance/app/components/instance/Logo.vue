<script setup lang="ts">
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
