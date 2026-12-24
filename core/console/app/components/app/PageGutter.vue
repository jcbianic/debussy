<script setup lang="ts">
// The icons of a rail that is folded, one a section. It is drawn after the sections, which say themselves to the rail as they are set up, and reads them itself (`rail`, not its lists).
const props = defineProps<{ label: string; rail: Pick<RailSections, "sections" | "peek"> }>();
defineEmits<{ toggle: [name: string] }>();
const icons = useRailIcons(() => props.rail.sections.value);
const peeked = (s: RailIcon) => props.rail.peek.value?.name === s.name;
</script>

<template>
  <nav class="page__gutter" :aria-label="$t('shell.rail.sections', { label })" data-test="rail-gutter">
    <UTooltip v-for="s in icons" :key="s.name" :text="s.title" :disabled="peeked(s)" :content="{ side: 'left' }">
      <button type="button" class="page__close page__icon" :data-active="peeked(s) || undefined" :aria-label="railName(s)" aria-haspopup="dialog" :aria-expanded="peeked(s)"
              aria-controls="page-rail-peek" @click="$emit('toggle', s.name)">
        <UIcon :name="s.icon" class="icon-l" />
        <i v-if="s.flag" class="page__dot" :data-kind="s.flag.kind" aria-hidden="true" />
        <b v-else-if="s.alert" class="page__tally" aria-hidden="true">{{ s.alert.count }}</b>
      </button>
    </UTooltip>
  </nav>
</template>
