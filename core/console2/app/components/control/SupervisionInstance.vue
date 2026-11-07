<script setup lang="ts">
// Un task-master (SUP-12) : son dernier réveil, ses cartes (classe, épisodes ouverts : ce qui deviendra un incident), son mémo et son fil.
// Chaque carte mène à sa fiche et à ses incidents. Les âges se calculent de `now` (l'instant de la dernière lecture).
import type { SupervisionInstanceView } from "../../../contract-guildery/supervision";

const props = defineProps<{ instance: SupervisionInstanceView; now: number }>();
const live = computed(() => props.instance.slots.filter((s) => !s.endedAt));
const ended = computed(() => props.instance.slots.filter((s) => s.endedAt));
const WAKE: Record<string, string> = { running: "en cours", done: "fini", failed: "échoué", stopped: "arrêté", lost: "perdu", unknown: "inconnu" };
</script>

<template>
  <article class="inst" :data-down="instance.down || undefined" :aria-label="`Task-master ${instance.id}`">
    <header>
      <h3><UIcon name="i-lucide-user-cog" class="size-4" />{{ instance.id }}</h3>
      <span v-if="instance.down" class="badge bad">en panne</span>
      <span v-else-if="instance.retiredAt" class="badge">retiré</span>
      <span class="meta">{{ instance.slots.length }}/5 cartes · {{ instance.failures }} échec{{ instance.failures > 1 ? "s" : "" }} de suite</span>
    </header>
    <p v-if="instance.wake" class="wake">
      Dernier réveil {{ agoOf(instance.wake.at, now) }} · {{ WAKE[instance.wake.status] ?? instance.wake.status }}
      <span v-if="instance.wake.wakesToday"> · {{ instance.wake.wakesToday }} aujourd'hui</span>
      <span v-if="instance.wake.reason" class="why">{{ instance.wake.reason }}</span>
    </p>
    <p v-else class="wake muted">Jamais réveillé.</p>

    <ul class="slots">
      <li v-for="s in live" :key="s.card" :data-attention="ATTENTION.has(s.cardClass ?? '') || undefined">
        <div class="row">
          <NuxtLink class="card" :to="`/board/tasks/${s.card}`">{{ s.card }}</NuxtLink>
          <span class="cls">{{ classLabel(s.cardClass) }}<template v-if="s.classSince"> · {{ agoOf(s.classSince, now) }}</template></span>
          <NuxtLink class="inc" :to="`/control/incidents?card=${s.card}`">incidents</NuxtLink>
        </div>
        <p v-for="e in s.episodes" :key="e.id" class="ep">Épisode ouvert : {{ causeLabel(e.cause) }}<template v-if="e.since">, {{ agoOf(e.since, now) }}</template><template v-if="e.step"> · {{ e.step }}</template><template v-if="e.detail"> · {{ e.detail }}</template></p>
      </li>
      <li v-for="s in ended" :key="s.card" class="ended">
        <div class="row">
          <NuxtLink class="card" :to="`/board/tasks/${s.card}`">{{ s.card }}</NuxtLink>
          <span class="cls">{{ s.outcome === "landed" ? "livrée" : s.outcome === "close" ? "fermée" : "réassignée" }} {{ agoOf(s.endedAt, now) }}</span>
          <NuxtLink class="inc" :to="`/control/incidents?card=${s.card}`">incidents</NuxtLink>
        </div>
      </li>
      <li v-if="!instance.slots.length" class="muted">Aucune carte.</li>
    </ul>

    <details v-if="instance.memo" class="memo">
      <summary>Mémo · {{ agoOf(instance.memo.at, now) }}</summary>
      <p>{{ instance.memo.text }}</p>
    </details>
    <ControlSupervisionThread v-if="instance.threads.length" :messages="instance.threads" :now="now" />
  </article>
</template>

<style scoped>
.inst { min-width: 0; padding: 14px 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); display: flex; flex-direction: column; gap: 10px; }
.inst[data-down] { border-color: var(--sk-bad); }
header { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 10px; }
h3 { display: inline-flex; align-items: center; gap: 6px; margin: 0; font: 600 14px var(--sk-font-mono); }
.badge { padding: 1px 8px; border-radius: 99px; background: var(--sk-sunk); font: 600 11px var(--sk-font-ui); color: var(--sk-ink2); }
.badge.bad { background: color-mix(in oklab, var(--sk-bad) 16%, transparent); color: var(--sk-bad); }
.meta { margin-left: auto; font-size: 12px; color: var(--sk-ink3); }
.wake { margin: 0; font-size: 12.5px; color: var(--sk-ink2); }
.why { display: block; margin-top: 2px; color: var(--sk-ink3); font-family: var(--sk-font-mono); font-size: 11.5px; overflow-wrap: anywhere; }
.muted { color: var(--sk-ink3); font-size: 12.5px; }
.slots { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.slots li { padding: 6px 8px; border-radius: calc(var(--sk-radius) - 2px); background: var(--sk-sunk); }
.slots li[data-attention] { background: color-mix(in oklab, var(--sk-warn) 14%, transparent); }
.slots li.ended { opacity: .7; }
.row { display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 10px; }
.card { font: 500 12.5px var(--sk-font-mono); color: var(--sk-ink); text-decoration: none; overflow-wrap: anywhere; }
.card:hover { text-decoration: underline; }
.cls { font-size: 12.5px; color: var(--sk-ink2); }
.inc { margin-left: auto; font: 600 12px var(--sk-font-ui); color: var(--sk-accent); text-decoration: none; }
.ep { margin: 4px 0 0; font-size: 12px; color: var(--sk-ink2); }
.memo summary { cursor: pointer; font-size: 12.5px; color: var(--sk-ink2); }
.memo p { margin: 6px 0 0; font-size: 12.5px; white-space: pre-wrap; color: var(--sk-ink); }
</style>
