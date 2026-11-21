<script setup lang="ts">
// The header's pill: the instance's capacity at a glance (the runs going over the cap, and how many wait), tinted by how full it is, and in its
// popover the fill as a bar, the cap with a minus and a plus (set one at a time within the view's bounds), where it comes from, the way back to the
// environment's, and the link to the Sessions page, where the budget is set. Nothing before a first reading. Presenter: the layout reads the
// capacity and the ceilings and sets the cap (useSessionCeilings).
import type { Capacity, Ceilings } from "../../utils/sessions";

const props = defineProps<{ capacity: Capacity | null; ceilings: Ceilings | null; busy: boolean; error: string }>();
defineEmits<{ set: [cap: number]; reset: [] }>();
const open = ref(false);
const { t } = useI18n();
const label = useLabel();
const tone = computed(() => {
  const c = props.capacity;
  if (!c) return "ok";
  if (c.budget_held) return "bad";
  return c.running >= c.cap || c.waiting > 0 ? "warn" : "ok";
});
const fill = computed(() => (props.capacity && props.capacity.cap > 0 ? Math.min(100, (props.capacity.running / props.capacity.cap) * 100) : 0));
const title = computed(() => (props.capacity ? t("session.capacityPill.title", { running: props.capacity.running, cap: props.capacity.cap, waiting: props.capacity.waiting }) : ""));
</script>

<template>
  <UPopover v-if="capacity" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="capacity-pill" :data-tone="tone" :title="title" data-test="capacity-pill">
      <span class="capacity-pill__dot" aria-hidden="true" />
      <span class="capacity-pill__value num" data-test="capacity-pill-ratio">{{ capacity.running }}/{{ capacity.cap }}</span>
      <span v-if="capacity.waiting > 0" class="capacity-pill__wait num" data-test="capacity-pill-waiting">+{{ capacity.waiting }}</span>
    </button>
    <template #content>
      <div class="capacity-pop" data-test="capacity-pop">
        <p class="capacity-pop__title">{{ $t('session.capacityPill.heading') }}</p>
        <svg class="capacity-pop__bar" :data-tone="tone" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
          <rect class="capacity-pop__track" width="100" height="6" rx="3" />
          <rect class="capacity-pop__fill" :width="fill" height="6" rx="3" />
        </svg>
        <p class="capacity-pop__said" data-test="capacity-pop-said">
          {{ $t('session.capacityPill.said', { running: capacity.running, cap: capacity.cap }) }}<template v-if="capacity.waiting > 0">{{ $t('session.capacityPill.saidWaiting', { n: capacity.waiting }) }}</template>
        </p>
        <p v-if="capacity.budget_held" class="capacity-pop__held" data-test="capacity-pop-held">{{ $t('session.capacityPill.budgetHeld') }}</p>
        <p v-else-if="capacity.paused" class="capacity-pop__held" data-test="capacity-pop-paused">{{ $t('session.capacityPill.paused') }}</p>
        <template v-if="ceilings">
          <div class="capacity-pop__set">
            <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" :aria-label="$t('session.ceilings.less')" :disabled="busy || ceilings.cap <= ceilings.cap_min" data-test="capacity-less" @click="$emit('set', ceilings.cap - 1)" />
            <span class="num capacity-pop__cap" data-test="capacity-cap">{{ ceilings.cap }}</span>
            <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" :aria-label="$t('session.ceilings.more')" :disabled="busy || ceilings.cap >= ceilings.cap_max" data-test="capacity-more" @click="$emit('set', ceilings.cap + 1)" />
            <span class="capacity-pop__source" data-test="capacity-source">{{ $t('session.ceilings.perTime', { source: label(CAP_SOURCES[ceilings.cap_source]) }) }}</span>
          </div>
          <UButton v-if="ceilings.cap_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="capacity-reset" @click="$emit('reset')">{{ $t('session.ceilings.reset') }}</UButton>
        </template>
        <BaseNotice v-if="error" tone="bad" data-test="capacity-error">{{ error }}</BaseNotice>
        <NuxtLink to="/observability/sessions" class="capacity-pop__link" data-test="capacity-link" @click="open = false">
          {{ $t('session.capacityPill.link') }} <UIcon name="i-lucide-arrow-right" class="icon-s" />
        </NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
