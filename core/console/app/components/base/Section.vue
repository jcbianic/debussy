<script setup lang="ts">
// Une section de page : un petit titre, son contenu dessous.
defineProps<{ title: string }>();
</script>

<template>
  <section class="section">
    <h2 class="section-title">{{ title }}</h2>
    <slot />
  </section>
</template>
