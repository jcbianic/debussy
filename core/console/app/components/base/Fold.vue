<script setup lang="ts">
// A foldable section: its `name`, a literal of the source (never `:name`: the lint refuses it), which the section carries as its data-test, so that
// an extension that observes the console knows it (ADR 0086); its icon and its title (and a flag (what awaits the Director), a count or a state on
// the right, in a `tone` and said in full by `countLabel`), its content that folds.
const props = defineProps<{ name: string; title: string; icon: string; count?: string | number; countTitle?: string; tone?: Tone; countLabel?: string; flag?: RailFlag }>();
const open = defineModel<boolean>("open", { default: true });
const el = useTemplateRef<HTMLElement>("el");
const rail = useRailSection({ get name() { return props.name; }, get icon() { return props.icon; }, get title() { return props.title; }, get flag() { return props.flag; },
  get alert() { return props.tone && props.count !== undefined ? { count: props.count, label: props.countLabel ?? String(props.count) } : undefined; }, open, el });
const peeked = computed(() => rail?.peeked.value ?? false);
// Its content is made the first time it is seen, open in a rail that shows it or in the rail's popover, then kept: what is typed in it stays.
const made = ref(false);
watchEffect(() => { if (peeked.value || (open.value && (!rail || rail.shown()))) made.value = true; });
const body = useTemplateRef<HTMLElement>("body");
// The very element is moved with the DOM, not copied (the instance, its draft and its state stay): a Teleport that toggles `disabled` tried to put it back before an anchor it had left.
// The popover is in the top layer: an overlay of Nuxt UI (UPopover, UTooltip) put in a section would be drawn under it, so a section holds none.
watch(peeked, (now) => {
  const to = now ? rail?.into.value : el.value;
  if (body.value && to && body.value.parentNode !== to) to.appendChild(body.value);
}, { flush: "post" });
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
    <div v-if="made" v-show="open || peeked" ref="body" class="fold__body"><slot /></div>
  </section>
</template>
