<script setup lang="ts" generic="T extends string">
// One choice among a few options, as joined buttons. `label` names the group for screen readers; a `disabled` option stays shown, its
// `hint` saying why it cannot be chosen; an `alert` (a dot, its words said to a screen reader) marks an option that needs the reader; a `tag` (an id) is shown beside its label, in monospace; an `icon` is drawn before it, `iconLabel` saying what it means to a screen reader.
defineProps<{ options: readonly { id: T; label: string; tag?: string; icon?: string; iconLabel?: string; alert?: string; hint?: string; disabled?: boolean }[]; label: string }>();
const model = defineModel<T>({ required: true });
</script>

<template>
  <div class="segmented" role="group" :aria-label="label">
    <button v-for="o in options" :key="o.id" type="button" :title="o.hint" :aria-pressed="model === o.id" :disabled="o.disabled" @click="model = o.id"><UIcon v-if="o.icon" :name="o.icon" class="segmented__icon" aria-hidden="true" />{{ o.label }}<span v-if="o.icon && o.iconLabel" class="sr-only">{{ ` ${o.iconLabel}` }}</span><template v-if="o.alert"><span class="segmented__dot" aria-hidden="true" /><span class="sr-only">{{ `, ${o.alert}` }}</span></template><small v-if="o.tag" class="mono segmented__tag">{{ o.tag }}</small></button>
  </div>
</template>
