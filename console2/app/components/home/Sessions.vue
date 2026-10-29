<script setup lang="ts">
import type { HomeSession } from "~/utils/home";

// Les sessions en cours : leur rôle, la tâche qu'elles servent (titre de la carte, à défaut « hors carte ») et depuis quand elles tournent.
defineProps<{ items: HomeSession[] }>();
</script>

<template>
  <ul class="sess" role="list" aria-label="Sessions en cours">
    <li v-for="s in items" :key="s.id" class="srow" :data-tone="s.tone">
      <span class="role">{{ s.label }}</span>
      <span class="id">{{ s.task || s.id }}</span>
      <span class="ttl" :class="{ mut: !s.title }" :title="s.title ?? 'Session hors carte'">{{ s.title ?? "hors carte" }}</span>
      <span class="dur"><span class="sr-only">depuis </span>{{ dur(s.min) }}</span>
    </li>
  </ul>
</template>

<style scoped>
.sess { display: flex; flex-direction: column; gap: 4px; margin: 0; padding: 0; list-style: none; }
.srow { --stp: var(--st-framing); display: grid; grid-template-columns: 112px 58px minmax(0, 1fr) auto; align-items: center; gap: 8px; padding: 5px 10px; font-size: 12px; border-radius: var(--sk-radius); }
.srow[data-tone="building"] { --stp: var(--st-building); }
.srow[data-tone="review"] { --stp: var(--st-review); }
.role { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink2); white-space: nowrap; }
.id { font: 600 12px var(--sk-font-mono); color: var(--sk-ink); white-space: nowrap; }
.ttl { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mut { color: var(--sk-ink3); }
.dur { color: var(--sk-ink2); white-space: nowrap; }
html[data-skin="strip"] .srow { background: var(--stp); border: 1px solid var(--sk-line); }
html[data-skin="partition"] .srow { padding-left: 4px; }
html[data-skin="partition"] .role::before { content: ""; display: inline-block; width: 11px; height: 8px; margin-right: 6px; border-radius: 50%; transform: rotate(-22deg); background: var(--stp); }
@media (max-width: 640px) {
  .srow { grid-template-columns: minmax(0, 1fr) auto; grid-template-areas: "role dur" "id id" "ttl ttl"; gap: 2px 8px; }
  .role { grid-area: role; } .id { grid-area: id; } .ttl { grid-area: ttl; } .dur { grid-area: dur; }
}
</style>
