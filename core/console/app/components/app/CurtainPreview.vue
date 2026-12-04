<script setup lang="ts">
// The palette's « Voir l'écran de chargement »: the waiting curtain (`down`) drawn full screen over the page, as a preview only (nothing asked of the
// server, useReachable untouched). Escape or a click puts it away; the page under it was never touched.
const open = defineModel<boolean>("open", { required: true });
const close = () => { open.value = false; };
const keydown = (e: KeyboardEvent) => { if (open.value && e.key === "Escape") close(); };
onMounted(() => window.addEventListener("keydown", keydown));
onBeforeUnmount(() => window.removeEventListener("keydown", keydown));
</script>

<template>
  <div v-if="open" data-test="curtain-preview" @click="close"><AppCurtain state="down" /></div>
</template>
