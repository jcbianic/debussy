<script setup lang="ts">
// A foldable section: its `name`, a literal of the source (never `:name`: the lint refuses it), which the section carries as its data-test, so that an extension that observes the console knows it (ADR 0086); its icon and its title (and a flag (what awaits the Director), a count or a state on the right, in a `tone` and said in full by `countLabel`), its content that folds. Open by default; its `meta` slot says more in the head (text only), and its `actions` slot sits beside it, a button of its own. Inside a
// page's rail it declares itself to it: the rail folded into a gutter shows its icon, which unfolds the rail and opens the section.
const props = defineProps<{ name: string; title: string; icon: string; count?: string | number; countTitle?: string; tone?: Tone; countLabel?: string; flag?: RailFlag }>();
const open = defineModel<boolean>("open", { default: true });
const el = useTemplateRef<HTMLElement>("el");
useRailSection({ get icon() { return props.icon; }, get title() { return props.title; }, get flag() { return props.flag; },
  get alert() { return props.tone && props.count !== undefined ? { count: props.count, label: props.countLabel ?? String(props.count) } : undefined; }, open, el });
</script>

<template>
  <section ref="el" class="fold" :data-test="name" :data-open="open || undefined">
    <div class="fold__bar">
      <button type="button" class="fold__head" :aria-expanded="open" @click="open = !open">
        <UIcon :name="icon" class="icon-s fold__icon" />
        <span class="fold__title">{{ title }}</span><span v-if="flag" class="fold__flag" :data-kind="flag.kind" data-test="fold-flag">{{ flag.label }}</span><span v-if="$slots.meta" class="fold__meta"><slot name="meta" /></span><b v-if="count !== undefined" class="num" :data-tone="tone" :title="countLabel ?? countTitle" :aria-label="countLabel">{{ count }}</b>
        <UIcon name="i-lucide-chevron-down" class="icon-s fold__chevron" />
      </button>
      <slot name="actions" />
    </div>
    <div v-show="open" class="fold__body"><slot /></div>
  </section>
</template>
