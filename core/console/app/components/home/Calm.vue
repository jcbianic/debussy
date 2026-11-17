<script setup lang="ts">
// Nothing awaits the Director, and both reads said so: a plain sentence, and the way back to work, the board last opened (the Home does not
// redirect, which would hide that all is well). Without a board, the way to define one. Presenter.
defineProps<{ resume: { id: string; name: string } | null }>();
</script>

<template>
  <section class="home-calm" aria-label="Rien à traiter" data-test="home-calm">
    <p class="home-calm__said"><UIcon name="i-lucide-circle-check" class="icon-l" /><b>Rien n'attend votre décision.</b></p>
    <NuxtLink v-if="resume" :to="boardPath(resume.id)" class="home-calm__go" data-test="home-resume">Reprendre le board {{ resume.name }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
    <NuxtLink v-else to="/instance" class="home-calm__go" data-test="home-no-board">Aucun board : en définir un sur la page Instance <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
  </section>
</template>
