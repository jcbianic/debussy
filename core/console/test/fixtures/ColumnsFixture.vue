<script setup lang="ts">
// BaseColumns as a page's template draws it, for app/components/base/Columns.test.ts: with a `mark` slot of a template, which Vue compiles
// stable, so the `mark` it forwards to the tiles is stable too, and a tile is drawn again only when its own props change (a test's mount
// gives its slots by hand, never stable). Its props and every other attribute go to BaseColumns.
import type { CardColumn, PlacedCard } from "../../app/utils/tile";

defineOptions({ inheritAttrs: false });
defineProps<{ columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: { board: string; id: number }) => string; sessionTo: (id: string) => string }>();
</script>

<template>
  <BaseColumns v-bind="$attrs" :columns="columns" :strays="strays" :busy="busy" :card-to="cardTo" :session-to="sessionTo">
    <template #mark="{ card }"><i data-test="mark">{{ card.id }}</i></template>
  </BaseColumns>
</template>
