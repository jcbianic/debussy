<script setup lang="ts">
// The band that heads the Home: the light « Ça tourne ? » (the worst level of the instance, a link to the tab that watches its worst part), four counters
// (what awaits the Director, what runs, what waits in line, what failed), each a button that filters the threads below, the quota's gauge, and the place of
// « + Demande » (a slot, empty until a demand can be made). Calm turns the hand into a tick. While the reads are not done the figures are dashes.
// Presenter: it computes nothing, the Home hands it the verdict, the figures and the filter pressed.
import type { HomeBand, HomeFilter, HomeHealth, HomeScope } from "~/utils/home";

defineProps<{ band: HomeBand; health: HomeHealth; filter: HomeScope; loading?: boolean }>();
const emit = defineEmits<{ filter: [key: HomeFilter] }>();
const ICONS: Record<HomeFilter, string> = { hand: "i-lucide-hand", agent: "i-lucide-play", queued: "i-lucide-pause", failed: "i-lucide-circle-alert" };
</script>

<template>
  <section class="band" :aria-label="$t('shell.home.band.label')" :aria-busy="loading ? 'true' : undefined" :data-calm="band.calm ? '' : undefined" data-test="home-band">
    <NuxtLink :to="health.to" class="band__health" :data-level="loading ? undefined : health.level" :title="$t('shell.home.health')" data-test="home-health">
      <span class="band__dot" aria-hidden="true" /><b role="status" data-test="home-health-said">{{ loading ? $t('shell.home.band.reading') : health.headline }}</b>
    </NuxtLink>
    <div class="band__counts">
      <button v-for="c in band.counts" :key="c.key" type="button" class="band__count" :data-filter="c.key" :data-tone="c.tone || undefined" :data-zero="c.zero || undefined" :aria-pressed="filter === c.key" @click="emit('filter', c.key)">
        <UIcon v-if="c.tone !== 'ok'" :name="ICONS[c.key]" class="icon-s" />
        <span class="band__n num">{{ c.tone === 'ok' ? '✓' : c.n ?? '–' }}</span>
        <span class="band__label">{{ c.said }}</span>
      </button>
    </div>
    <div class="band__quota" data-test="home-quota">
      <span>{{ $t('shell.home.parts.quota') }}</span>
      <template v-if="band.quota.state === 'ok'">
        <span class="band__gauge" :data-level="band.quota.level" role="meter" :aria-valuenow="band.quota.pct" aria-valuemin="0" aria-valuemax="100" :aria-label="$t('shell.home.parts.quota')"><i :style="{ width: `${band.quota.pct}%` }" /></span>
        <b class="num">{{ band.quota.said }}</b>
      </template>
      <span v-else>{{ band.quota.said }}</span>
    </div>
    <div class="band__demand" data-test="home-demand"><slot name="demand" /></div>
  </section>
</template>
