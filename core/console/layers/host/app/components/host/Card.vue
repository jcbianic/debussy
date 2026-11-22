<script setup lang="ts">
// The header's card: the machine at a glance (its level, each measure's share), and in its popover each measure with a bar tinted by its
// level, the numbers behind it, a thermal line apart (degrees or pressure, tinted, never a bar nor a share, nothing in the button), when it was read, and the way to its history. Nothing before the first read.
import type { HostView } from "../../utils/host";

defineProps<{ host: HostView | null }>();
const open = ref(false);
const { t } = useI18n();
const tongue = useTongue();
const { hour } = useFormat();
</script>

<template>
  <UPopover v-if="host" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="host-card" :data-tone="hostTone(host.level)" :aria-label="t('host.cardLabel', { level: hostLevelWords(host.level, tongue) })" data-test="host-card">
      <UIcon name="i-lucide-cpu" class="icon-s" />
      <span class="host-card__dot" aria-hidden="true" />
      <span v-for="m in host.measures" :key="m.key" class="host-card__value num" :data-tone="hostTone(m.level)">
        <small>{{ tongue.label(HOST_SHORT[m.key]) }}</small>{{ hostPct(m.pct) }}
      </span>
    </button>
    <template #content>
      <div class="host-pop" data-test="host-pop">
        <p class="host-pop__head">
          <BasePill :tone="hostTone(host.level)">{{ hostLevelWords(host.level, tongue) }}</BasePill>
          <span>{{ t("host.readAt", { time: hour(host.at) }) }}</span>
        </p>
        <ul class="host-pop__list">
          <li v-for="m in host.measures" :key="m.key" class="host-pop__row" :data-test="`host-pop-${m.key}`">
            <span class="host-pop__label">{{ tongue.label(HOST_LABELS[m.key]) }}</span>
            <svg class="host-pop__bar" :data-tone="hostTone(m.level)" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
              <rect class="host-pop__track" width="100" height="6" rx="3" />
              <rect class="host-pop__fill" :width="Math.min(100, Math.max(2, m.pct))" height="6" rx="3" />
            </svg>
            <span class="host-pop__pct num">{{ hostPct(m.pct) }}</span>
            <span class="host-pop__detail">{{ hostDetail(host, m.key, tongue) }}</span>
          </li>
          <li v-if="host.thermal" class="host-pop__row host-pop__row--thermal" :data-tone="hostTone(host.thermal.level)" data-test="host-pop-thermal">
            <span class="host-pop__label">{{ t("host.thermal.label") }}</span>
            <span class="host-pop__reading num">{{ hostThermalLine(host.thermal, tongue).value }}</span>
            <span class="host-pop__detail">{{ hostThermalLine(host.thermal, tongue).detail }}</span>
          </li>
        </ul>
        <NuxtLink to="/observability/host" class="host-pop__link" data-test="host-pop-link" @click="open = false">{{ t("host.seeHistory") }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
