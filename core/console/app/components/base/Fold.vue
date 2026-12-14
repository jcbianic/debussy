<script setup lang="ts">
// A foldable section: its `name`, a literal of the source (never `:name`: the lint refuses it), which the section carries as its data-test, so that an extension that observes the console knows it (ADR 0086); its icon and its title (and a flag (what awaits the Director), a count or a state on the right, in a `tone` and said in full by `countLabel`), its content that folds. Open by default; its `meta` slot says more in the head (text only), and its `actions` slot sits beside it, a button of its own. Inside a
// page's rail it declares itself to it: the rail folded into a gutter shows its icon, which opens the section alone in the rail's popover: its body is then moved there
// (the very element, moved with the DOM and not copied: the instance, its draft and its state stay; a Teleport that toggles `disabled` tried to put it back before an anchor it had left), and the section is open. The popover is in the top layer: an overlay of Nuxt UI (UPopover,
// UTooltip) put in a section would be drawn under it, so a section holds none (none does today).
const props = defineProps<{ name: string; title: string; icon: string; count?: string | number; countTitle?: string; tone?: Tone; countLabel?: string; flag?: RailFlag }>();
const open = defineModel<boolean>("open", { default: true });
const el = useTemplateRef<HTMLElement>("el");
const rail = useRailSection({ get name() { return props.name; }, get icon() { return props.icon; }, get title() { return props.title; }, get flag() { return props.flag; },
  get alert() { return props.tone && props.count !== undefined ? { count: props.count, label: props.countLabel ?? String(props.count) } : undefined; }, open, el });
const peeked = computed(() => rail?.peeked.value ?? false);
const body = useTemplateRef<HTMLElement>("body");
// In the popover, the body is moved to the rail's `into`; out of it, back at the end of its section (where the template put it).
watch(peeked, (now) => {
  const to = now ? rail?.into.value : el.value;
  if (body.value && to && body.value.parentNode !== to) to.appendChild(body.value);
}, { flush: "post" });
</script>

<template>
  <section ref="el" class="fold" :data-test="name" :data-open="open || undefined" :data-peeked="peeked || undefined">
    <div class="fold__bar">
      <button type="button" class="fold__head" :aria-expanded="open" @click="open = !open">
        <UIcon :name="icon" class="icon-s fold__icon" />
        <span class="fold__title">{{ title }}</span><span v-if="flag" class="fold__flag" :data-kind="flag.kind" data-test="fold-flag">{{ flag.label }}</span><span v-if="$slots.meta" class="fold__meta"><slot name="meta" /></span><b v-if="count !== undefined" class="num" :data-tone="tone" :title="countLabel ?? countTitle" :aria-label="countLabel">{{ count }}</b>
        <UIcon name="i-lucide-chevron-down" class="icon-s fold__chevron" />
      </button>
      <slot name="actions" />
    </div>
    <div v-show="open || peeked" ref="body" class="fold__body"><slot /></div>
  </section>
</template>
