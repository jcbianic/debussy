<script setup lang="ts">
// « Débloquer » (proposition 2026-11-03-d2) : ouvre la conversation avec le maestro sur ce qui coince sur cette carte (utils/unblock.ts).
defineProps<{ thread: string | null; about: string }>();
</script>

<template>
  <UButton v-if="thread" :to="unblockLink(thread, about)" icon="i-lucide-lock-open" label="Débloquer" color="neutral" variant="outline" size="sm"
           class="self-center" :title="`Dire au maestro ce qui coince sur ${about} : il agit dans le même tour et relance la carte`" />
</template>
