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
// Nuxt may take the cold-start template out before the mount: its animations are read here, at the setup, and handed on at the mount.
const inherited = import.meta.client ? (document.querySelector("[data-test=curtain]:not(#__nuxt *)")?.getAnimations({ subtree: true }).map((a) => ({ startTime: a.startTime as number | null })) ?? []) : [];
const drawing = useTemplateRef<HTMLElement>("drawing");
onMounted(() => { if (inherited.length) carryAnimations(inherited, drawing.value?.getAnimations({ subtree: true }) ?? []); });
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
