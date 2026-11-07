
<script setup lang="ts">
import type { ReadingStance } from '~~/types/reading-stance'
import CoachReadingStanceSelector from '../../frontend/app/components/coach/CoachReadingStanceSelector.vue'
const q = new URLSearchParams(location.search)
const v = q.get('v') || 'today'
const hit = q.get('hit') === '1'
const stance = ref<ReadingStance>('incomplete')
const avail = (q.get('avail') || 'incomplete,complete').split(',') as ReadingStance[]
const caption = ref(q.get('cap') || '')
;(window as any).setCaption = (s: string) => { caption.value = s }
;(window as any).stance = stance
const title = { today: "Aujourd'hui (release/1.3.14)", plan: '#2226 tel que prévu (cadenas → bulle au toucher)', fallback: 'Repli B (cadenas hors des pastilles)' }[v]
</script>
<template>
  <UApp>
    <div class="min-h-screen bg-default p-3" :class="{ 'show-hit': hit }">
      <p class="mb-2 font-mono text-[11px] uppercase tracking-wider text-dimmed">{{ title }}</p>
      <div class="rounded-lg border border-default bg-elevated p-3">
        <p class="mb-3 font-serif text-base font-semibold text-highlighted">Lecture du coach</p>
        <CoachReadingStanceSelector v-if="v === 'today'" v-model="stance" :available-stances="avail" />
        <StanceSelectorPlan v-else-if="v === 'plan'" v-model="stance" :available-stances="avail" />
        <StanceSelectorFallback v-else v-model="stance" :available-stances="avail" />
        <p class="mt-3 type-caption text-muted">Posture choisie : <b data-chosen>{{ $t(`coach.readingStance.stances.${stance}.label`) }}</b></p>
      </div>
      <div v-if="caption" class="fixed inset-x-2 bottom-2 z-50 rounded-lg bg-inverted px-3 py-2 text-[13px] leading-snug text-inverted shadow-lg" v-html="caption" />
    </div>
  </UApp>
</template>
<style>
.show-hit [data-hit], .show-hit [data-slot="item"] { outline: 1px dashed rgb(220 38 38 / .8); outline-offset: 0; }
.show-hit button[aria-label] { background: rgb(220 38 38 / .18) !important; outline: 2px solid rgb(220 38 38) !important; }
.show-hit [data-slot="item"] { outline: 2px solid rgb(37 99 235 / .7); }
.tapdot { position: fixed; z-index: 9999; width: 26px; height: 26px; margin: -13px 0 0 -13px; border-radius: 50%; background: rgb(234 88 12 / .55); border: 2px solid rgb(234 88 12); pointer-events: none; transition: opacity .6s; }
</style>
