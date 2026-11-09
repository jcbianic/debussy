<script setup lang="ts">
// The files deposited on a card, oldest first: their type as its board names it, the name they were deposited with, who deposited them
// and when; an image is shown, every file opens.
import type { CardArtifact } from "../../utils/cards";

defineProps<{ card: number; artifacts: CardArtifact[] }>();
</script>

<template>
  <ul v-if="artifacts.length" class="card-artifacts" data-test="card-artifacts">
    <li v-for="a in artifacts" :key="a.id">
      <p class="card-artifact-head">
        <BasePill>{{ a.label }}</BasePill>
        <a :href="cardArtifactUrl(card, a.id)" target="_blank" rel="noopener" class="card-link">{{ a.name }}</a>
        <small>{{ a.actor_name }} · {{ shortTime(a.at) }}</small>
      </p>
      <img v-if="cardArtifactIsImage(a)" :src="cardArtifactUrl(card, a.id)" :alt="a.name" class="card-artifact-image" loading="lazy">
    </li>
  </ul>
  <BaseEmpty v-else>Rien n'est déposé.</BaseEmpty>
</template>
