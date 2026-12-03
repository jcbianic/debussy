<script setup lang="ts">
// What every page shows while the console cannot reach its server (a restart, an update, started from the console, the terminal or a
// session), and what the Director's door (/login) is drawn on: a moonlit lake. `down`: the drawing waits, the page comes back by itself (composables/useReachable.ts);
// `failed`: nothing answered for 3 minutes, the scene stops and dims, a cartouche drawn here takes the place of the waiting one (its word
// is the scene's `<use>`) and the Director may try again, the button having the focus; `up`: the server answers, the scene runs with no entry
// fade and no delay, the waiting cartouche gives way to the slot, drawn in a cartouche of the door (card 178). Everything the string draws, and moves, is
// utils/curtain.ts and assets/css/components/curtain.css (the layout's cold-start template draws the same, without Vue).
import lake from "../../assets/brand/clair-de-lune.svg.txt?raw";
import type { Kept } from "../../composables/useCurtain";

const props = defineProps<{ state: "up" | "down" | "failed"; status?: string; kept?: Kept | null }>();   // `kept`: the scene the browser kept, or null (the lake)
defineEmits<{ retry: [] }>();
const { t } = useI18n();
// Checked again whatever the caller says: what reaches v-html is the lake or a scene wholly of the language.
const scene = computed(() => sceneOr(props.kept?.scene) ?? lake);
const html = computed(() => curtainHtml(scene.value, { status: props.status ?? t('shell.curtain.restarting'), slow: t('shell.curtain.slow') }));
// The cold-start template (outside #__nuxt, in Nuxt's loader) is still there now, and Nuxt may take it out before the mount: its animations are read here,
// (their start times copied now: a removed element's animations are cancelled) and handed on at the mount. Nothing on the server, nor under reduced motion (no template, no animation).
const inherited = import.meta.client ? (document.querySelector("[data-test=curtain]:not(#__nuxt *)")?.getAnimations({ subtree: true }).map((a) => ({ startTime: a.startTime as number | null })) ?? []) : [];
const drawing = useTemplateRef<HTMLElement>("drawing");
onMounted(() => { if (inherited.length) carryAnimations(inherited, drawing.value?.getAnimations({ subtree: true }) ?? []); });
const failed = useTemplateRef<HTMLElement>("failed");
// The cartouche exists once the page is drawn: the focus waits for it (at mount, or when the wait turns into a failure).
watch(() => props.state, async (state) => {
  if (state !== "failed") return;
  await nextTick();
  failed.value?.querySelector("button")?.focus({ preventScroll: true });
}, { immediate: true });
</script>

<template>
  <div class="curtain-host" :data-state="state">
    <!-- eslint-disable-next-line vue/no-v-html -- our own drawing, escaped by curtainHtml -->
    <div ref="drawing" class="curtain-host__drawing" v-html="html" />
    <div v-if="state === 'up'" class="curtain__cartouche curtain-door"><slot /></div>
    <div v-if="state === 'failed'" ref="failed" class="curtain__cartouche curtain-failed" data-test="curtain-failed">
      <svg class="curtain__word" viewBox="0 0 34 8" aria-hidden="true"><use href="#curtain-word" /></svg>
      <p role="alert">{{ t('shell.curtain.failed') }}</p>
      <UButton class="curtain__retry" icon="i-lucide-rotate-cw" :label="t('shell.curtain.retry')" data-test="curtain-retry" @click="$emit('retry')" />
    </div>
  </div>
</template>
