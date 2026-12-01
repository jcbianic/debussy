<script setup lang="ts">
// A region for test/fixtures/Region.test.ts: an identifier in; it reads, draws and acts through its layer's composable.
const props = defineProps<{ id: string }>();
const { thing, ping } = useFixtureThing(() => props.id);
</script>

<template>
  <section>
    <p data-test="label">{{ thing?.label }}</p>
    <button type="button" @click="ping">{{ $t("shell.ask.optional", 1) }}</button>
  </section>
</template>
