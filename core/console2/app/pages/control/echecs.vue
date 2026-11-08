<script setup lang="ts">
// Échecs : combien ça échoue, pourquoi, où, et ce que ça coûte. Même règle que Coûts & modèles : en réel, la réponse de `/api/consumption` fait foi.
const { gw } = useControl();
const { status } = useConsumptionLive();
</script>

<template>
  <template v-if="gw.live.value">
    <ControlLiveFailures v-if="status === 'unsupported'" />
    <ControlHistoryLive v-else part="failures" />
  </template>
  <ControlHistory v-else-if="gw.has('consumption')" part="failures" />
  <ComingSoon v-else title="Échecs" text="L'historique des échecs (causes, lieu, coût gaspillé) arrive avec le cœur : il ne le produit pas encore." />
</template>
