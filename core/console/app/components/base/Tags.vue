<script setup lang="ts">
// Des étiquettes avec un compte : un nom, un nombre (d'usages, d'appels). Rien quand il n'y en a pas.
defineProps<{ tags: readonly { label: string; count: number; icon?: string }[] }>();
</script>

<template>
  <ul v-if="tags.length" class="tags" role="list">
    <li v-for="t in tags" :key="t.label"><UIcon v-if="t.icon" :name="t.icon" class="icon-s" />{{ t.label }}<b class="num">{{ t.count }}</b></li>
  </ul>
</template>
