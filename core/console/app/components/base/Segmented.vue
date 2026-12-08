<script setup lang="ts" generic="T extends string">
// One choice among a few options, as joined buttons. `label` names the group for screen readers; a `disabled` option stays shown, its
// `hint` saying why it cannot be chosen (in a tooltip, and, for an option with an `image`, to screen readers); a `level` (1 to 5) draws a gauge of five rising bars, that many full, and says its label to screen readers alone; `busy` (a write under way) disables every option and makes the chosen one beat; an `alert` (a dot, its words said to a screen reader) marks an option that needs the reader; an `image` (a url) is drawn before it as a decorative `<img alt="">`; a `tag` (an id) is shown beside its label, in monospace; the slot `option` (given the option) draws a richer label than its text; an `icon` is drawn before it, `iconLabel` saying what it means to a screen reader.
defineProps<{ options: readonly { id: T; label: string; tag?: string; image?: string; icon?: string; iconLabel?: string; alert?: string; hint?: string; disabled?: boolean; level?: 1 | 2 | 3 | 4 | 5 }[]; label: string; busy?: boolean }>();
const model = defineModel<T>({ required: true });
// Wider than its place, the group scrolls: the chosen option is brought into view, on mount and when it changes. Only the group's own
// `scrollLeft` moves, never the window or an ancestor (`scrollIntoView` would scroll them all).
const root = ref<HTMLElement | null>(null);
const reveal = () => {
  const group = root.value;
  const chosen = group?.querySelector<HTMLElement>("[aria-pressed=true]");
  if (!group || !chosen) return;
  const [g, c] = [group.getBoundingClientRect(), chosen.getBoundingClientRect()];
  if (c.left < g.left) group.scrollLeft += c.left - g.left;
  else if (c.right > g.right) group.scrollLeft += c.right - g.right;
};
onMounted(reveal);
watch(model, () => nextTick(reveal));
</script>

<template>
  <div ref="root" class="segmented" role="group" :aria-label="label">
    <button v-for="o in options" :key="o.id" type="button" :title="o.hint" :aria-pressed="model === o.id" :disabled="o.disabled || busy" :data-busy="(busy && model === o.id) || undefined" @click="model = o.id"><span v-if="o.level" class="segmented__gauge" aria-hidden="true"><i v-for="k in 5" :key="k" :data-on="k <= o.level || undefined" /></span><span v-if="o.level" class="sr-only">{{ o.label }}</span><img v-if="o.image" :src="o.image" alt="" width="16" height="16" class="segmented__image"><UIcon v-if="o.icon" :name="o.icon" class="segmented__icon" aria-hidden="true" /><template v-if="!o.level"><slot name="option" v-bind="o">{{ o.label }}</slot></template><span v-if="o.icon && o.iconLabel" class="sr-only">{{ ` ${o.iconLabel}` }}</span><template v-if="o.alert"><span class="segmented__dot" aria-hidden="true" /><span class="sr-only">{{ `, ${o.alert}` }}</span></template><span v-if="o.image && o.disabled && o.hint" class="sr-only">{{ ` (${o.hint})` }}</span><small v-if="o.tag" class="mono segmented__tag">{{ o.tag }}</small></button>
  </div>
</template>
