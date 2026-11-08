<script setup lang="ts">
// Une section repliable d'un rail : son titre (et un compte ou un état à droite), son contenu qui se replie. Ouverte par défaut.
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
