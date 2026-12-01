<script setup lang="ts">
// A new instance: no board, no thread, nothing to attend to. A plain sentence, and the two ways to start: the instance's steward, who helps define a first
// board, and the page where a board is defined. Presenter.
</script>

<template>
  <section class="panel home-fresh" :aria-label="$t('shell.home.fresh.label')" data-test="home-fresh">
    <p class="home-fresh__said">{{ $t('shell.home.fresh.said') }}</p>
    <p>{{ $t('shell.home.fresh.hint') }}</p>
    <div class="home-fresh__acts">
      <NuxtLink to="/instance#instance-sessions" class="home-calm__go" data-test="home-fresh-steward"><UIcon name="i-lucide-bot-message-square" class="icon-s" /> {{ $t('shell.home.fresh.steward') }}</NuxtLink>
      <NuxtLink to="/instance/boards" class="home-calm__go" data-test="home-fresh-board"><UIcon name="i-lucide-kanban" class="icon-s" /> {{ $t('shell.home.fresh.board') }}</NuxtLink>
    </div>
  </section>
</template>
