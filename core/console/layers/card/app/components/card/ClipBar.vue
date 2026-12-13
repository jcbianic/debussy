<script setup lang="ts">
// The one bar of a proof's clips (card 507): play or pause, the position and « m:ss / length », for every clip at once. It only draws; `cardClips` holds the clock.
const props = defineProps<{ playing: boolean; at: number; length: number; linked: boolean }>();
const emit = defineEmits<{ toggle: []; seek: [seconds: number] }>();
const { t } = useI18n();
const said = (s: number) => cardVideoAt(s) || "0:00";
const text = computed(() => `${said(props.at)} / ${said(props.length)}`);
</script>

<template>
  <div class="card-clip-bar" role="group" :aria-label="linked ? t('card.captures.clipLinked') : undefined" data-test="card-clip-bar">
    <UButton size="sm" color="neutral" variant="outline" :icon="playing ? 'i-lucide-pause' : 'i-lucide-play'" :aria-label="playing ? t('card.captures.clipPause') : t('card.captures.clipPlay')" data-test="card-clip-toggle" @click="emit('toggle')" />
    <input
      type="range" min="0" :max="length" step="0.1" :value="at" class="card-clip-bar__range" :aria-label="t('card.captures.clipPosition')" :aria-valuetext="text" data-test="card-clip-range"
      @input="emit('seek', Number(($event.target as HTMLInputElement).value))"
    >
    <span class="card-clip-bar__time num" data-test="card-clip-time">{{ text }}</span>
    <span v-if="linked" class="card-clip-bar__linked">{{ t("card.captures.clipLinked") }}</span>
  </div>
</template>
