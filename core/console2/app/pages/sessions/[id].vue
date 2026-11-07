<script setup lang="ts">
// Démo mock : la session simulée, avec fil, pause et arrêt. Cœur : le détail réel, en lecture seule (le fil en direct n'existe pas encore).
const { gw } = useConsole();
</script>

<template>
  <ComingSoon v-if="!gw.has('sessions')" title="Session" text="Le détail d'une session arrive avec le cœur : il ne liste pas encore ses sessions." />
  <SessionLive v-else-if="gw.live.value" />
  <SessionDemo v-else />
</template>
