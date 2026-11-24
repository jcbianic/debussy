<script setup lang="ts">
// One of the two numbers of a steward's conversations, as an icon and a figure: « open » (information, neutral) or « yours » (a call to act, the
// Director's tone, neutral again at 0). The words are its tooltip and for the screen reader. The pill and the column's head draw it. A presenter.
const props = defineProps<{ kind: "open" | "yours"; n: number }>();
const { t } = useI18n();
const words = computed(() => (props.kind === "open" ? t("board.stewards.openTalks", props.n) : t("board.stewards.yoursTalks", props.n)));
</script>

<template>
  <span class="talk-count" :data-kind="kind" :data-zero="n === 0 ? '' : undefined" :title="words">
    <UIcon :name="kind === 'open' ? 'i-lucide-message-square' : 'i-lucide-message-circle-reply'" class="icon-s" />
    <span class="num" aria-hidden="true">{{ n }}</span>
    <span class="sr-only">{{ words }}</span>
  </span>
</template>
