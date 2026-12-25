<script setup lang="ts">
// What the day holds, in counts.
const props = defineProps<{ facts: { lines: number; cards: number; agents: number; artifacts: number; prs: number } }>();
const { t } = useI18n();
const shown = computed(() => [
  { icon: "i-lucide-list", n: props.facts.lines, text: t("board.network.facts.lines", { n: props.facts.lines }, props.facts.lines) },
  { icon: "i-lucide-square-kanban", n: props.facts.cards, text: t("board.network.facts.cards", { n: props.facts.cards }, props.facts.cards) },
  { icon: "i-lucide-users", n: props.facts.agents, text: t("board.network.facts.agents", { n: props.facts.agents }, props.facts.agents) },
  { icon: "i-lucide-paperclip", n: props.facts.artifacts, text: t("board.network.facts.artifacts", { n: props.facts.artifacts }, props.facts.artifacts) },
  { icon: "i-lucide-git-pull-request", n: props.facts.prs, text: t("board.network.facts.prs", { n: props.facts.prs }, props.facts.prs) },
]);
</script>

<template>
  <p class="day-facts">
    <span v-for="f in shown" :key="f.icon" class="day-facts__one" data-test="day-fact"><UIcon :name="f.icon" class="icon-m" /><b>{{ f.n }}</b> {{ f.text }}</span>
  </p>
</template>
