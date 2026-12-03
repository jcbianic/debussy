<script setup lang="ts">
// The region of what a session is doing now (ADR 0104 D3): given its id and `signature`, what its owner knows of it, it reads the session with the last step of its latest run when the
// signature changes (never on a timer) and gives `run` (its duration, last step and failure, null when none) to its slot, which the owner draws. An empty `session` reads nothing.
const props = defineProps<{ session: string; signature: string; now: number }>();
const { run } = useSessionNow(() => props.session, () => props.signature, () => props.now);
</script>

<template>
  <slot :run="run" />
</template>
