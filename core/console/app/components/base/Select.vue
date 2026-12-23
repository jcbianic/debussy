<script setup lang="ts">
/** A native list inside a `UFormField`: it takes the id the field's label points to, and what the field says of it (Nuxt UI gives them to its own inputs alone). */
defineProps<{ options: readonly { id: string; label: string }[]; placeholder?: string }>();
const model = defineModel<string>({ required: true });
const { id, ariaAttrs } = useFormField();
</script>

<template>
  <select :id="id" v-model="model" class="select" v-bind="ariaAttrs">
    <option v-if="placeholder" value="">{{ placeholder }}</option>
    <option v-for="o in options" :key="o.id" :value="o.id">{{ o.label }}</option>
  </select>
</template>
