<script setup lang="ts">
// Coûts & modèles : quel modèle, pour quel type de tâche, à quel coût, et où ça tourne.
// En réel, la page se fie à la réponse de `/api/consumption`, pas à `gw.has('consumption')` (un ancien cœur ne déclare pas ses features) :
// un cœur qui ne la sert pas (404) retombe sur la version calculée sur les 50 dernières sessions.
const { gw } = useControl();
const { status } = useConsumptionLive();
</script>

<template>
  <template v-if="gw.live.value">
    <ControlLiveCosts v-if="status === 'unsupported'" />
    <ControlHistoryLive v-else part="costs" />
  </template>
  <ControlHistory v-else-if="gw.has('consumption')" part="costs" />
  <ComingSoon v-else title="Coûts & modèles" text="L'historique par jour (quota, coût, placement, modèles) arrive avec le cœur : il ne le produit pas encore." />
</template>
