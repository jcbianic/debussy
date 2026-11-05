<script setup lang="ts">
// Le fil d'un superviseur (SUP-12) : les messages reçus (en attente : pas encore lus par un réveil ; lus) et ses réponses, du plus ancien au
// plus récent. Les âges se calculent de `now`.
import type { SupervisionMessageView } from "../../../contract-guildery/supervision";

defineProps<{ messages: SupervisionMessageView[]; now: number }>();
const fromLabel = (m: SupervisionMessageView) => (m.from === "director" ? "Toi" : m.from === "tick" ? "Le tick" : m.from === "boardmaster" ? "Board Master" : m.from);
const STATE = { pending: "en attente", read: "lu", reply: "réponse" } as const;
</script>

<template>
  <ol class="thread" aria-label="Fil">
    <li v-for="(m, i) in messages" :key="`${m.at}-${i}`" :data-state="m.state">
      <p class="who"><b>{{ fromLabel(m) }}</b> · {{ agoOf(m.at, now) }} · <span class="st">{{ STATE[m.state] }}</span></p>
      <p class="txt">{{ m.text }}</p>
    </li>
  </ol>
</template>

<style scoped>
.thread { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
li { padding: 6px 10px; border-left: 2px solid var(--sk-line2); }
li[data-state="reply"] { border-left-color: var(--sk-accent); }
li[data-state="pending"] { border-left-color: var(--sk-warn); }
.who { margin: 0; font-size: 11.5px; color: var(--sk-ink3); }
.who b { color: var(--sk-ink2); }
.txt { margin: 2px 0 0; font-size: 12.5px; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
