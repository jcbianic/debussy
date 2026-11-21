<script setup lang="ts">
// The keepers of a task steward, a line each (status, what it is doing, the cards it keeps, its cost): a click chooses it, which filters the queue
// and picks who is talked to, and a second click lets the filter go. Presenter: the page holds the choice.
import type { BoardStewardState } from "../../utils/boardStewards";

defineProps<{ entry: BoardStewardState; chosen: string; target: string; now: number }>();
defineEmits<{ choose: [name: string] }>();
const line = (m: BoardStewardState, k: BoardStewardState["keepers"][number]) => {
  const status = boardKeeperStatus(m, k);
  if (status === "off") return "suspendu avec le poste";
  if (status === "running") return k.last_card ? `traite n° ${k.last_card}` : "au travail";
  if (status === "failed") return "en échec";
  return k.last_said ? `au repos · « ${k.last_said} »` : "au repos";
};
</script>

<template>
  <ul class="steward-keepers" data-test="steward-keepers">
    <li v-for="k in entry.keepers" :key="k.name">
      <button type="button" class="steward-keeper" :aria-pressed="chosen === k.name" :data-test="`steward-keeper-${k.name}`" @click="$emit('choose', k.name)">
        <span class="steward-dot" :data-status="boardKeeperStatus(entry, k)" />
        <span class="steward-keeper__text"><b>{{ k.name }}</b><small>{{ line(entry, k) }}</small></span>
        <span class="steward-keeper__figures">
          <span>{{ k.cards.length }} {{ k.cards.length > 1 ? "cartes" : "carte" }}</span><span>{{ usd(k.cost_usd) }}</span>
          <UIcon v-if="target === k.name" name="i-lucide-message-square" class="icon-s" title="C'est à lui que vous parlez" />
        </span>
      </button>
    </li>
  </ul>
</template>
