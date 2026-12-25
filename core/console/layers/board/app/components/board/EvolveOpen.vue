<script setup lang="ts">
// The requests of the board already open, recalled under a dialog so that none is asked twice (card 669); nothing when there is none.
defineProps<{ requests: { id: number; title: string; state_label: string }[] }>();
const { t } = useI18n();
</script>

<template>
  <p v-if="requests.length" class="board-evolve-open" data-test="board-evolve-open">
    {{ t('board.evolve.already') }}
    <NuxtLink v-for="c in requests" :key="c.id" :to="cardPath(c)" class="board-evolve-open__card num" :title="c.title">{{ c.id }} <small>{{ c.state_label }}</small></NuxtLink>
  </p>
</template>
