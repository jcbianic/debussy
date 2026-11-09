<script setup lang="ts">
// The exploration of the card types: for each board, its types (their path, what they are for) and how many of their cards not
// archived are in progress, succeeded, failed, as the brick counted them. A type leads to its cards (the list below, on the page); the
// one chosen is marked. Presenter: the counts and the choice in, links out.
import type { CardFilter, CardTypeCount, CardTypes } from "../../utils/cards";

const props = defineProps<{ types: CardTypes; chosen: CardFilter }>();
const COLUMNS: TableColumn[] = [
  { id: "type", label: "Type" }, { id: "path", label: "Chemin" },
  { id: "in_progress", label: "En cours", class: "num" }, { id: "success", label: "Réussies", class: "num" }, { id: "failure", label: "Échouées", class: "num" },
];
const rowAttrs = (board: string) => (c: CardTypeCount) => {
  const chosen = props.chosen.board === board && props.chosen.type === c.type.id;
  return { "data-test": "card-type-row", "data-selected": chosen || undefined, "aria-current": chosen ? "true" : undefined };
};
</script>

<template>
  <section v-for="b in types.boards" :key="b.board" class="card-section" :data-test="`card-types-${b.board}`">
    <h2>{{ b.name }}</h2>
    <BaseTable v-if="b.types.length" :rows="b.types" :columns="COLUMNS" :row-key="(c) => c.type.id" :row-attrs="rowAttrs(b.board)">
      <template #cell-type="{ row }">
        <NuxtLink :to="cardTypePath({ board: b.board, type: row.type.id })" class="card-link">{{ row.type.label }}</NuxtLink>
        <small v-if="row.type.description" class="card-type-what">{{ row.type.description }}</small>
      </template>
      <template #cell-path="{ row }"><code>{{ row.type.states.join(" → ") }}</code></template>
    </BaseTable>
    <p v-else class="card-none">Pas encore de type de carte : aucune carte ne s'y pose.</p>
    <p v-if="b.off_type" class="card-none" data-test="card-off-type">{{ b.off_type }} carte(s) dont le type n'est plus déclaré.</p>
  </section>
  <p v-if="types.unboarded" class="card-none card-section" data-test="card-unboarded">{{ types.unboarded }} carte(s) sans board.</p>
</template>
