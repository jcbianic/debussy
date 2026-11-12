<script setup lang="ts">
// A page's header: the title, a line of meta below, an optional description under it, the actions on the right.
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <h1 class="page-title"><slot name="title" /></h1>
      <slot name="meta" />
      <slot name="description" />
    </div>
    <div class="page-head__actions"><slot name="actions" /></div>
  </header>
</template>
