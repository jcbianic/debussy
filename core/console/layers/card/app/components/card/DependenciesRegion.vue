<script setup lang="ts">
// Region (ADR 0104 D3): the cards this one waits for and those it blocks (card 641), each with a cross that takes the link off.
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ card: string }>();
const { t } = useI18n();
const { waits, frees, busy, failure, off } = useCardDependencies(() => props.card);
const arrived = computed(() => waits.value.filter((c) => c.tone === "arrived").length);
const ends = computed(() => [
  { key: "waits", icon: "i-lucide-lock", label: t("card.deps.waits"), count: `${arrived.value}/${waits.value.length}`, cards: waits.value, take: (c: CardDetail["blocks"][number]) => off(props.card, c.id) },
  { key: "frees", icon: "i-lucide-lock-open", label: t("card.deps.frees"), count: frees.value.length, cards: frees.value, take: (c: CardDetail["blocks"][number]) => off(c.id, props.card) },
].filter((e) => e.cards.length));
</script>

<template>
  <div class="rail-deps">
    <template v-for="e in ends" :key="e.key">
      <p class="rail-deps__head"><UIcon :name="e.icon" class="icon-s" />{{ e.label }} <b class="num">{{ e.count }}</b></p>
      <ul class="rail-deps__list">
        <li v-for="c in e.cards" :key="c.id" class="rail-deps__row" data-test="card-dep">
          <BaseDep :id="c.id" :to="cardPath(c)" :tone="c.tone" :state="c.archived ? t('card.deps.archived') : c.label" />
          <span class="rail-deps__still">{{ c.still.length ? t("card.deps.still", { cards: c.still.join(", ") }) : "" }}</span>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :disabled="busy" :aria-label="t('card.deps.off', { card: c.id })" :title="t('card.deps.off', { card: c.id })" @click="e.take(c)" />
          <NuxtLink :to="cardPath(c)" class="rail-deps__title">{{ c.title }}</NuxtLink>
        </li>
      </ul>
    </template>
    <p v-if="failure" class="rail-deps__failure" role="alert">{{ failure }}</p>
  </div>
</template>
