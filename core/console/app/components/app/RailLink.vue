<script setup lang="ts">
// A `room` entry (a board) keeps the room of its hint and its bar until the counts are read, which the server waits for a moment only.
const props = defineProps<{ item: NavItem; current?: boolean; collapsed: boolean }>();
defineEmits<{ resume: [id: string] }>();
const { t } = useI18n();
// Folded, the link has no text: its name is its label then what its badge counts, said by the tooltip as by `aria-label`.
const name = computed(() => [props.item.paused ? t("shell.link.paused", { label: props.item.label }) : props.item.label,
  ...(props.collapsed && props.item.badge ? [String(props.item.badgeLabel ?? props.item.hint ?? props.item.badge)] : [])].join(", "));
const broken = ref(new Set<string>());
</script>

<template>
  <div class="rail__row" :data-paused="item.paused || undefined">
  <UTooltip :text="name" :delay-duration="collapsed ? 0 : undefined" :kbds="kbds(item.keys?.[0])" :content="{ side: 'right' }" :disabled="!collapsed && !item.keys?.length && !item.paused">
    <NuxtLink :to="item.to" class="rail__link" :aria-current="current ? 'page' : undefined" :aria-label="collapsed ? name : undefined" :data-test="`nav-${item.id}`">
      <img v-if="item.image && !broken.has(item.image)" :src="item.image" alt="" class="rail__img" @error="broken.add(item.image)">
      <BaseMark v-else-if="item.tint" :icon="item.icon" :tint="item.tint" :data-test="`nav-${item.id}-mark`" />
      <UIcon v-else :name="item.icon" class="icon-l" />
      <span v-if="!collapsed" class="rail__text"><b>{{ item.label }}</b><small v-if="item.hint" :data-test="`nav-${item.id}-hint`">{{ item.hint }}</small><small v-else-if="item.room" class="rail__room" aria-hidden="true">&nbsp;</small>
        <span v-if="item.pipeline?.length" class="rail__pipe" role="img" :data-test="`nav-${item.id}-pipeline`"
              :aria-label="t('shell.link.pipeline', { states: item.pipeline.map((s) => t('shell.link.state', { label: s.label, n: s.n })).join(', ') })">
          <i v-for="s in item.pipeline" :key="s.id" :data-empty="s.n ? undefined : ''" :style="{ flex: s.n, background: `color-mix(in oklab, var(--sk-rail-ok) ${s.progress}%, var(--sk-rail-ink2))` }" :title="t('shell.link.stateTitle', { label: s.label, n: s.n })" />
        </span><span v-else-if="item.room" class="rail__pipe" aria-hidden="true" /></span>
      <span v-if="item.tag" class="rail__chip" :data-test="`nav-${item.id}-tag`">{{ item.tag }}</span>
      <span v-if="item.badge" class="rail__badge" :data-tone="item.badgeTone" :data-test="`nav-${item.id}-badge`"><span aria-hidden="true">{{ item.badge }}</span><span class="sr-only">{{ item.badgeLabel ?? item.hint ?? item.badge }}</span></span>
    </NuxtLink>
  </UTooltip>
  <button v-if="item.paused && !collapsed" type="button" class="rail__resume" :aria-label="t('shell.link.resume', { label: item.label })" :data-test="`nav-${item.id}-resume`" @click="$emit('resume', item.id)"><UIcon name="i-lucide-play" class="icon-s" /></button>
  </div>
</template>
