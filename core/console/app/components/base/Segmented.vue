<script setup lang="ts" generic="T extends string">
// Un choix parmi quelques options, en boutons collés. `label` nomme le groupe pour les lecteurs d'écran.
defineProps<{ options: readonly { id: T; label: string; hint?: string }[]; label: string }>();
const model = defineModel<T>({ required: true });
</script>

<template>
  <div class="segmented" role="group" :aria-label="label">
    <button v-for="o in options" :key="o.id" type="button" :title="o.hint" :aria-pressed="model === o.id" @click="model = o.id">{{ o.label }}</button>
  </div>
</template>
