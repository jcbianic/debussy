<script setup lang="ts">
// La charge de la passerelle : sessions en cours sur le plafond, messages en attente, pause.
defineProps<{ capacity: Capacity }>();
</script>

<template>
  <p class="sess-capacity" data-test="capacity">
    <span>{{ capacity.running }}/{{ capacity.cap }} en cours</span>
    <span>{{ capacity.waiting }} message(s) en attente</span>
    <BasePill v-if="capacity.paused" tone="warn" outline>PAUSE</BasePill>
  </p>
</template>
