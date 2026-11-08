<script setup lang="ts">
// Ce qu'une carte montre au centre de sa page : ce qui est demandé, et son journal. Présentateur : la page la lit.
import type { CardDetail } from "../../utils/cards";

defineProps<{ detail: CardDetail }>();
</script>

<template>
  <section class="card-section">
    <h2>Ce qui est demandé</h2>
    <p v-if="detail.card.brief" class="card-brief" data-test="card-brief">{{ detail.card.brief }}</p>
    <BaseEmpty v-else>Rien n'est écrit.</BaseEmpty>
  </section>
  <section class="card-section">
    <h2>Journal</h2>
    <CardJournal :journal="detail.journal" />
  </section>
</template>
