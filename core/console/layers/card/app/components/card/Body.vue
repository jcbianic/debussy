<script setup lang="ts">
// What a card shows in the middle of its page: what is asked, and its journal.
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
