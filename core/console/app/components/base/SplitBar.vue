<script setup lang="ts">
import type { CardSplit } from "../../utils/split";

const props = defineProps<{ cards: CardSplit["cards"] }>();
const { t } = useI18n();
const kinds = computed(() => props.cards.map((c) => ({ id: c.id, title: t("shell.split.subTitle", { id: c.id, title: c.title }), kind: subCardKind(c) })));
const label = computed(() => {
  const ended = kinds.value.filter((k) => k.kind === "done" || k.kind === "closed").length;
  const you = kinds.value.filter((k) => k.kind === "you").length;
  return [ended && t("shell.split.ended", { n: ended }), you && t("shell.split.waiting", { n: you })].filter(Boolean).join(", ");
});
</script>

<template>
  <span class="splitbar" role="img" :aria-label="label" data-test="split-bar">
    <i v-for="k in kinds" :key="k.id" :data-kind="k.kind" :title="k.title" data-test="split-box" />
  </span>
</template>
