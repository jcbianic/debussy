<script setup lang="ts">
// Les incidents listés (SUP-12) : de simples entrées, une par épisode fermé, les plus récentes d'abord. Aucun cycle de vie : rien ne
// s'acquitte ni ne se ferme ici ; ce qui est ouvert maintenant se lit dans Supervision.
import type { IncidentView } from "../../../contract-guildery/supervision";

defineProps<{ incidents: IncidentView[]; now: number }>();
const when = (iso?: string) => (iso ? new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "–");
</script>

<template>
  <ol class="list" aria-label="Incidents">
    <li v-for="(i, k) in incidents" :key="i.episode ?? `${i.at}-${k}`">
      <div class="row">
        <span class="cause">{{ causeLabel(i.cause) }}</span>
        <NuxtLink v-if="i.card" class="card" :to="`/board/tasks/${i.card}`">{{ i.card }}</NuxtLink>
        <span v-else class="card muted">{{ i.board || i.kind }}</span>
        <span class="at" :title="i.at">{{ when(i.at) }} · {{ agoOf(i.at, now) }}</span>
      </div>
      <p class="facts">
        <span>durée {{ durOf(i.durationS) }}</span>
        <span v-if="i.step">étape {{ i.step }}</span>
        <span>issue {{ outcomeLabel(i.outcome) }}</span>
        <span v-if="i.detectedBy">vu par {{ i.detectedBy }}</span>
        <span v-if="i.remedies.length">remèdes : {{ i.remedies.map((r) => `${r.act} (${r.by})`).join(", ") }}</span>
      </p>
      <p v-if="i.detail" class="detail">{{ i.detail }}</p>
    </li>
  </ol>
</template>

<style scoped>
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
li { padding: 8px 12px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); min-width: 0; }
.row { display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 12px; }
.cause { font: 600 13px var(--sk-font-ui); }
.card { font: 500 12.5px var(--sk-font-mono); color: var(--sk-accent); text-decoration: none; overflow-wrap: anywhere; }
.at { margin-left: auto; font-size: 12px; color: var(--sk-ink3); white-space: nowrap; }
.facts { display: flex; flex-wrap: wrap; gap: 2px 14px; margin: 4px 0 0; font-size: 12px; color: var(--sk-ink2); }
.detail { margin: 4px 0 0; font-size: 12px; color: var(--sk-ink3); overflow-wrap: anywhere; }
.muted { color: var(--sk-ink3); }
</style>
