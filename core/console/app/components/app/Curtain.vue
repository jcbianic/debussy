<script setup lang="ts">
// What every page shows while the console cannot reach its server (a restart, an update, started from the console, the terminal or a
// session): the moon rises over a lake. `down`: the drawing waits, the page comes back by itself (composables/useReachable.ts);
// `failed`: nothing answered for 3 minutes, the drawing stops and the Director may try again. Everything it draws, and moves, is
// utils/curtain.ts and assets/css/components/curtain.css (the layout's cold-start template draws the same, without Vue).
import art from "../../assets/brand/clair-de-lune.100.txt?raw";

defineProps<{ state: "down" | "failed" }>();
defineEmits<{ retry: [] }>();
const { t } = useI18n();
const html = computed(() => curtainHtml(curtainArt(art), { status: t('shell.curtain.restarting'), slow: t('shell.curtain.slow') }));
</script>

<template>
  <div class="curtain-host" :data-state="state">
    <!-- eslint-disable-next-line vue/no-v-html -- our own drawing, escaped by curtainHtml -->
    <div class="curtain-host__drawing" v-html="html" />
    <div v-if="state === 'failed'" class="curtain-failed" data-test="curtain-failed">
      <p role="alert">{{ t('shell.curtain.failed') }}</p>
      <UButton icon="i-lucide-rotate-cw" :label="t('shell.curtain.retry')" data-test="curtain-retry" @click="$emit('retry')" />
    </div>
  </div>
</template>
