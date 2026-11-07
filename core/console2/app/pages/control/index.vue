<script setup lang="ts">
// Temps réel : ce qui tourne, où, et ce qui demande un geste. Branchée sur le cœur, l'écran se compose de ce qu'il produit
// (sessions, machine, quota, interrupteur) ; sinon, c'est le prototype complet sur données simulées.
const { gw } = useControl();
</script>

<template>
  <ControlNow v-if="gw.live.value" />
  <div v-else class="stack">
    <ControlKpisNow />
    <ControlPilot />
    <ControlAttention />
    <ControlConsumers />
    <ControlCapacity />
    <ControlSessions />
  </div>
</template>

<style scoped>
.stack { display: flex; flex-direction: column; gap: 16px; }
</style>
