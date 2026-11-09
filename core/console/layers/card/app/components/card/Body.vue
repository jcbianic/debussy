<script setup lang="ts">
// What a card shows in the middle of its page: the decisions it awaits (the Director decides here), what is asked, its artifacts, and
// its journal.
import type { CardChoice, CardDetail } from "../../utils/cards";

defineProps<{ detail: CardDetail; busy?: boolean; failure?: string }>();
defineEmits<{ decide: [choice: CardChoice] }>();
</script>

<template>
  <section v-if="detail.awaited.length && !detail.card.archived_at" class="card-section">
    <h2>Ce qu'elle attend</h2>
    <CardDecisions :decisions="detail.awaited" :busy="busy ?? false" :failure="failure ?? ''" @decide="(c) => $emit('decide', c)" />
  </section>
  <section class="card-section">
    <h2>Ce qui est demandé</h2>
    <p v-if="detail.card.brief" class="card-brief" data-test="card-brief">{{ detail.card.brief }}</p>
    <BaseEmpty v-else>Rien n'est écrit.</BaseEmpty>
  </section>
  <section v-if="detail.card.board" class="card-section">
    <h2>Artefacts</h2>
    <CardArtifacts :card="detail.card.id" :artifacts="detail.artifacts" />
  </section>
  <section class="card-section">
    <h2>Journal</h2>
    <CardJournal :journal="detail.journal" />
  </section>
</template>
