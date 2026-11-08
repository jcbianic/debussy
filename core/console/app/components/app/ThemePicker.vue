<script setup lang="ts">
// Le choix du skin : la liste et la valeur viennent du layout (useSkin). Le mode clair/sombre a son propre bouton.
defineProps<{ skins: readonly { id: SkinId; label: string; hint?: string }[] }>();
const skin = defineModel<SkinId>({ required: true });
</script>

<template>
  <BaseSegmented v-model="skin" :options="skins" label="Skin" data-test="skin" />
</template>
