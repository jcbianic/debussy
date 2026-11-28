<script setup lang="ts">
// A page's header: the title, a line of meta below, an optional description under it, the actions on the right. With `tools` it has two
// levels: the title and the actions on the first, then (the description, when there is one, and) the tools on a row of their own,
// which the compact header drops, unless `keepTools`: then it keeps them (the description it still drops), `data-tools="kept"`.
defineProps<{ keepTools?: boolean }>();
</script>

<template>
  <header class="page-head" :data-tools="$slots.tools ? (keepTools ? 'kept' : '') : undefined">
    <div class="page-head__main">
      <h1 class="page-title"><slot name="title" /></h1>
      <slot name="meta" />
      <slot v-if="!$slots.tools" name="description" />
    </div>
    <div class="page-head__actions"><slot name="actions" /></div>
    <div v-if="$slots.tools" class="page-head__below">
      <slot name="description" />
      <div class="page-head__tools"><slot name="tools" /></div>
    </div>
  </header>
</template>
