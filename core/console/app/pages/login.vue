<script setup lang="ts">
// The console's door (ADR 0023): the Director's key, typed here or brought by the link `debussy start` prints (/login#<key>), is
// given to the gateway, which sets the cookie that opens every other page; then the page that was asked for. Outside the shell: its
// header and sidebar read the gateway, which answers nobody else.
definePageMeta({ layout: false });
useHead({ title: "Clé du Directeur · Debussy" });
useSkin();   // the skin remembered, as the shell would set it
const route = useRoute();
const sending = ref(false);
const failure = ref("");

async function give(key: string) {
  sending.value = true;
  failure.value = "";
  try {
    await $fetch("/api/director", { method: "POST", body: { key } });
    await navigateTo(directorReturn(route.query.then), { replace: true });   // the link, its key with it, leaves the history
  } catch (e) {
    failure.value = errorText(e);
  } finally {
    sending.value = false;
  }
}

onMounted(() => {
  const key = directorKeyOf(window.location.hash);
  if (key) give(key);
});
</script>

<template>
  <AppDirectorKey :sending="sending" :failure="failure" @give="give" />
</template>
