<script setup lang="ts">
defineProps<{ tags: readonly { label: string; count: number; icon?: string }[] }>();
</script>

<template>
  <ul v-if="tags.length" class="tags" role="list">
    <li v-for="t in tags" :key="t.label"><UIcon v-if="t.icon" :name="t.icon" class="icon-s" />{{ t.label }}<b class="num">{{ t.count }}</b></li>
  </ul>
</template>
