<script setup lang="ts">
// Region (ADR 0104 D3): reads alone (useCardColumn), in the browser, and is not awaited (card 596); until the column answers it draws its group empty, to its width. It draws nothing for a card the board does not draw in a column.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const { place, reading, open } = useCardColumn(computed(() => props.card));
const { catalogue } = useKeyboard();
/** The key a command is bound to now, from the catalogue; it has one at an end too, where the command has no act (ADR 0031 D4). */
const keyOf = (id: string) => catalogue.value.find((c) => c.id === id)?.keys[0];
</script>

<template>
  <div v-if="!place && reading" class="card-column card-column--waiting" aria-hidden="true" data-test="card-column" />
  <div v-else-if="place" class="card-column" role="group" :aria-label="t('card.column.group', { label: place.label })" data-test="card-column">
    <span class="card-column__place num" data-test="card-column-place"><i18n-t keypath="card.column.place" tag="span" class="card-column__count" scope="global"><template #at><b>{{ place.at }}</b></template><template #of>{{ place.of }}</template></i18n-t><span class="card-column__dot" aria-hidden="true"> · </span><span class="card-column__label">{{ place.label }}</span></span>
    <span class="card-column__btns">
      <UTooltip :text="place.prev ? t('card.column.previousTitle', { n: place.prev.id, title: place.prev.title }) : t('card.column.first', { label: place.label })" :kbds="kbds(keyOf('card.column.previous'))">
        <button class="card-column__btn" type="button" :aria-disabled="!place.prev" :aria-label="t('card.column.previous')" :aria-keyshortcuts="keyOf('card.column.previous')" data-test="card-column-previous" @click="open(-1)"><UIcon name="i-lucide-chevron-left" /></button>
      </UTooltip>
      <UTooltip :text="place.next ? t('card.column.nextTitle', { n: place.next.id, title: place.next.title }) : t('card.column.last', { label: place.label })" :kbds="kbds(keyOf('card.column.next'))">
        <button class="card-column__btn" type="button" :aria-disabled="!place.next" :aria-label="t('card.column.next')" :aria-keyshortcuts="keyOf('card.column.next')" data-test="card-column-next" @click="open(1)"><UIcon name="i-lucide-chevron-right" /></button>
      </UTooltip>
    </span>
  </div>
</template>
