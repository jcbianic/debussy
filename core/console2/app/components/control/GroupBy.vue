<script setup lang="ts">
// « Regrouper par » : la dimension partagée par les deux onglets (contexte, activité, tâche).
const { groupBy } = useControl();
</script>

<template>
  <ControlSeg v-model="groupBy" :options="GROUP_BYS" label="Regrouper par" aria="Regrouper par" />
</template>
