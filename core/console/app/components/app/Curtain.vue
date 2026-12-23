<script setup lang="ts">
import lake from "../../assets/brand/clair-de-lune.svg.txt?raw";
import type { Kept } from "../../composables/useCurtain";

const props = defineProps<{ state: "up" | "down" | "failed" | "hub"; starting?: boolean; kept?: Kept | null }>();
defineEmits<{ retry: [] }>();
const { t } = useI18n();
// Checked again whatever the caller says: what reaches v-html is the lake or a scene wholly of the language.
const scene = computed(() => sceneOr(props.kept?.scene) ?? lake);
const name = computed(() => props.kept?.name || null);
const who = computed(() => name.value ?? "Debussy");
const by = computed(() => (props.kept?.version ? t('shell.curtain.poweredBy', { version: props.kept.version.replace(/^v/i, "") }) : null));
const status = computed(() => (props.starting ? t('shell.curtain.starting', { name: who.value }) : t('shell.curtain.restarting', { name: who.value })));
const html = computed(() => curtainHtml(scene.value, { status: status.value, slow: t('shell.curtain.slow'), name: name.value, by: by.value, listen: { label: t('shell.curtain.listen'), where: t('shell.curtain.listenWhere') } }));
// The scene already on screen: its animations are read here, at the setup (Nuxt may take the cold-start template out before the mount), and
// handed on at the mount. The lake takes over any, the door's among them; a wait takes only the template's, or « longer than usual » would show at once.
// A drawing with nothing left to run has played (a scene without a loop): the next one takes the page's own start, so it is born played.
const starts = (root: Element | null | undefined) => {
  const running = root?.getAnimations?.({ subtree: true });
  if (!running) return [];
  return running.length ? running.map((a) => ({ startTime: a.startTime as number | null })) : [{ startTime: 0 }];
};
const onScreen = () => [...document.querySelectorAll("[data-test=curtain]")].find((e) => props.state === "hub" || !e.closest("#__nuxt"));
const inherited = typeof document === "undefined" ? [] : starts(onScreen());
const drawing = useTemplateRef<HTMLElement>("drawing");
const carry = (from: { startTime: number | null }[]) => { if (from.length) carryAnimations(from, drawing.value?.getAnimations?.({ subtree: true }) ?? []); };
onMounted(() => carry(inherited));
// A rewritten drawing (the instance's name, read after the mount) is new to the browser: it takes over from the one it replaces.
watch(html, async () => { const from = starts(drawing.value); await nextTick(); carry(from); });
// The player has room in some windows only (ROOM): the query is the window's, read at the mount (the server draws the line, never the iframe) and kept as it changes.
const room = ref(false);
let query: MediaQueryList | undefined;
const read = () => { room.value = query?.matches ?? false; };
onMounted(() => { query = window.matchMedia(ROOM); read(); query.addEventListener("change", read); });
onBeforeUnmount(() => query?.removeEventListener("change", read));
const failed = useTemplateRef<HTMLElement>("failed");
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
    <div v-if="state === 'up'" class="curtain__cartouche curtain-door"><slot /><AppCurtainListen v-if="!room" class="curtain__listen--door" /></div>
    <AppCurtainMusic v-if="state === 'up' && room" />
    <slot v-if="state === 'hub'" />
    <div v-if="state === 'failed'" ref="failed" class="curtain__cartouche curtain-failed" data-test="curtain-failed">
      <AppCurtainName :name="name" />
      <p role="alert">{{ t('shell.curtain.failed', { name: who }) }}</p>
      <UButton class="curtain__retry" icon="i-lucide-rotate-cw" :label="t('shell.curtain.retry')" data-test="curtain-retry" @click="$emit('retry')" />
      <!-- eslint-disable-next-line vue/no-v-html -- byHtml escapes -->
      <span class="curtain__head" v-html="byHtml(name, by)" />
      <AppCurtainListen />
    </div>
  </div>
</template>
