<script setup lang="ts" generic="T extends string">
// One choice among a few options, as joined buttons. `label` names the group for screen readers; a `disabled` option stays shown, its
// `hint` saying why it cannot be chosen.
defineProps<{ options: readonly { id: T; label: string; hint?: string; disabled?: boolean }[]; label: string }>();
const model = defineModel<T>({ required: true });
</script>

<template>
  <div class="segmented" role="group" :aria-label="label">
    <button v-for="o in options" :key="o.id" type="button" :title="o.hint" :aria-pressed="model === o.id" :disabled="o.disabled" @click="model = o.id">{{ o.label }}</button>
  </div>
</template>
