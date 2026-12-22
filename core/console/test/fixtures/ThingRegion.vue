<script setup lang="ts">
const props = defineProps<{ id: string }>();
const { thing, ping } = useFixtureThing(() => props.id);
</script>

<template>
  <section>
    <p data-test="label">{{ thing?.label }}</p>
    <button type="button" @click="ping">{{ $t("shell.ask.optional", 1) }}</button>
  </section>
</template>
