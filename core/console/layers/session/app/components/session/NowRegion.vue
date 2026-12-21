<script setup lang="ts">
// reads the session when the signature changes, never on a timer
const props = defineProps<{ session: string; signature: string; now: number }>();
const { run } = useSessionNow(() => props.session, () => props.signature, () => props.now);
</script>

<template>
  <slot :run="run" />
</template>
