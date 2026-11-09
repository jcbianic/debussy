<script setup lang="ts">
// A foldable section of a rail: its title (and a count or a state on the right), its content that folds. Open by default.
defineProps<{ title: string; count?: string | number }>();
const open = defineModel<boolean>("open", { default: true });
</script>

<template>
  <section class="fold" :data-open="open || undefined">
    <button type="button" class="fold__head" :aria-expanded="open" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" />
      <span>{{ title }}</span><b v-if="count !== undefined" class="num">{{ count }}</b>
    </button>
    <div v-show="open" class="fold__body"><slot /></div>
  </section>
</template>
