<script setup lang="ts">
// Region (ADR 0104 D3): reads alone (useCardColumn), in the browser, and is not awaited (card 596); until the column answers it draws its group empty, to its width. It draws nothing for a card the board does not draw in a column.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const { place, reading, open } = useCardColumn(computed(() => props.card));
const { catalogue } = useKeyboard();
/** The key a command is bound to now, from the catalogue; it has one at an end too, where the command has no act (ADR 0031 D4: never written in the tooltip). */
const keyOf = (id: string) => catalogue.value.find((c) => c.id === id)?.keys[0];
const withKey = (text: string, id: string) => { const k = kbds(keyOf(id)).join("+"); return k ? `${text} (${k})` : text; };
</script>

<template>
  <div v-if="!place && reading" class="card-column card-column--waiting" aria-hidden="true" data-test="card-column"></div>
  <div v-else-if="place" class="card-column" role="group" :aria-label="t('card.column.group', { label: place.label })" data-test="card-column">
    <span class="card-column__place num" data-test="card-column-place"><b>{{ place.at }}</b> / {{ place.of }}<span class="card-column__dot" aria-hidden="true"> · </span><span class="card-column__label">{{ place.label }}</span></span>
    <span class="card-column__btns">
      <button class="card-column__btn" type="button" :aria-disabled="!place.prev" :aria-label="t('card.column.previous')" :aria-keyshortcuts="keyOf('card.column.previous')" :title="withKey(place.prev ? t('card.column.previousTitle', { n: place.at - 1, title: place.prev.title }) : t('card.column.first', { label: place.label }), 'card.column.previous')" data-test="card-column-previous" @click="open(-1)"><UIcon name="i-lucide-chevron-left" /></button>
      <button class="card-column__btn" type="button" :aria-disabled="!place.next" :aria-label="t('card.column.next')" :aria-keyshortcuts="keyOf('card.column.next')" :title="withKey(place.next ? t('card.column.nextTitle', { n: place.at + 1, title: place.next.title }) : t('card.column.last', { label: place.label }), 'card.column.next')" data-test="card-column-next" @click="open(1)"><UIcon name="i-lucide-chevron-right" /></button>
    </span>
  </div>
</template>
