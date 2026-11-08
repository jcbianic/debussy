<script setup lang="ts">
// L'en-tête d'une page : le titre, une ligne de méta dessous, les actions à droite.
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <h1 class="page-title"><slot name="title" /></h1>
      <slot name="meta" />
    </div>
    <div class="page-head__actions"><slot name="actions" /></div>
  </header>
</template>
