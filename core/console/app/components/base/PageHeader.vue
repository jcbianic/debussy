<script setup lang="ts">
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
