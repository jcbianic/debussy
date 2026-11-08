<script setup lang="ts">
// Le choix du skin : la liste vient de utils/skins.ts, la valeur est mémorisée dans un cookie. Le mode clair/sombre a son propre bouton.
const { skin, skins } = useSkin();
</script>

<template>
  <BaseSegmented v-model="skin" :options="skins" label="Skin" data-test="skin" />
</template>
