<script setup lang="ts">
// What a UTC day of the digest did, in a line: the cards that moved, the verdicts (green, sent back), those delivered and closed, and the
// waits for the Director that began (how many, the longest). Used by the rhythm's rows and by the frieze's day headers.
import type { JournalDigestDay } from "~/utils/journal";

const props = defineProps<{ day: JournalDigestDay }>();
const delivered = computed(() => props.day.ended.filter((e) => e.end === "success").length);
const closed = computed(() => props.day.ended.length - delivered.value);
</script>

<template>
  <span class="journal-facts">
    <span title="Cartes qui ont changé d'état"><UIcon name="i-lucide-milestone" />{{ day.moved.length }} ont bougé</span>
    <span class="journal-facts__ok" title="Verdicts verts"><UIcon name="i-lucide-check" />{{ day.green.length }}</span>
    <span class="journal-facts__bad" title="Cartes renvoyées"><UIcon name="i-lucide-x" />{{ day.not_green.length }}</span>
    <span title="Livrées et fermées"><UIcon name="i-lucide-flag" />{{ delivered }} livrée{{ delivered > 1 ? "s" : "" }}<template v-if="closed">, {{ closed }} fermée{{ closed > 1 ? "s" : "" }}</template></span>
    <span v-if="day.waits" class="journal-facts__wait" :title="`La plus longue : ${journalDuration(day.longest)}`"><UIcon name="i-lucide-clock" />{{ day.waits }} attente{{ day.waits > 1 ? "s" : "" }}, max {{ journalDuration(day.longest) }}</span>
  </span>
</template>
