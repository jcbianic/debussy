<script setup lang="ts">
// L'échange d'une session, dans l'ordre du temps : ses messages (envoyés, ou en attente) et le résultat de chaque run, mis en avant.
import type { Entry } from "../../utils/sessions";

defineProps<{ entries: Entry[] }>();
const head = (e: Entry) => `${e.who} · ${shortTime(e.at)}${e.state === "pending" ? " · en attente" : ""}`;
</script>

<template>
  <BaseFeed data-test="thread">
    <BaseFeedItem v-for="(e, i) in entries" :key="i" :head="head(e)" :emphasis="e.kind === 'result'">{{ e.body }}</BaseFeedItem>
  </BaseFeed>
</template>
