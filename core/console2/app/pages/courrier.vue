<script setup lang="ts">
// La page Décisions est débranchée (proposition 2026-11-03-d7) : on parle au maestro dans Conversations. L'adresse /courrier (un favori,
// un lien ancien) y mène. La passerelle sert toujours le courrier et les commandes d'ask (`ask-answer`, `ask-brief`) ; `useMail` et
// `utils/mail` restent, Conversations les utilise.
definePageMeta({ redirect: "/conversations" });
</script>

<template>
  <div />
</template>
