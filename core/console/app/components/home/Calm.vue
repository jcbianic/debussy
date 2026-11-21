<script setup lang="ts">
// Nothing awaits the Director, and both reads said so: a plain sentence, and the way back to work, the board last opened (the Home does not
// redirect, which would hide that all is well). Without a board, the way to define one. Presenter.
defineProps<{ resume: { id: string; name: string } | null }>();
</script>

<template>
  <section class="home-calm" :aria-label="$t('shell.home.calm')" data-test="home-calm">
    <p class="home-calm__said"><UIcon name="i-lucide-circle-check" class="icon-l" /><b>{{ $t('shell.home.calmSaid') }}</b></p>
    <NuxtLink v-if="resume" :to="boardPath(resume.id)" class="home-calm__go" data-test="home-resume">{{ $t('shell.home.resume', { name: resume.name }) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
    <NuxtLink v-else to="/instance" class="home-calm__go" data-test="home-no-board">{{ $t('shell.home.noBoard') }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
  </section>
</template>
