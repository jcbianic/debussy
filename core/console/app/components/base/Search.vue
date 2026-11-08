<script setup lang="ts">
// Un champ de recherche, nommé pour les lecteurs d'écran par `label`. Les attributs du composant vont au champ.
defineOptions({ inheritAttrs: false });
defineProps<{ label: string; placeholder?: string }>();
const query = defineModel<string>({ required: true });
</script>

<template>
  <UInput v-model="query" icon="i-lucide-search" :placeholder="placeholder" class="search" :aria-label="label" v-bind="$attrs" />
</template>
