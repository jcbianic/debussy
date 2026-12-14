<script setup lang="ts">
// What every page shows while the console cannot reach its server (a restart, an update, started from the console, the terminal or a
// session), and what the Director's door (/login) is drawn on: a moonlit lake. `down`: the drawing waits, the page comes back by itself (composables/useReachable.ts);
// `failed`: nothing answered for 3 minutes, the scene stops and dims, a cartouche drawn here takes the place of the waiting one (its name
// is the kept one, or the word) and the Director may try again, the button having the focus, the listening line (Clair de lune, a link to Spotify) under it as under the waiting one; `up`: the server answers, the scene runs with no entry
// fade and no delay, the waiting cartouche gives way to the slot, drawn in a cartouche of the door (card 178), and, where ROOM says there is room, a second one holding Spotify's player (card 320; AppCurtainMusic), beside the door or above the moon; elsewhere the door holds the listening line instead;
// `hub`: as `up`, but the slot is drawn as it is, over the scene (AppCurtainHub: its signs and its legend). Everything the string draws, and moves, is
// utils/curtain.ts and assets/css/components/curtain.css (the layout's cold-start template draws the same, without Vue).
import lake from "../../assets/brand/clair-de-lune.svg.txt?raw";
import type { Kept } from "../../composables/useCurtain";

const props = defineProps<{ state: "up" | "down" | "failed" | "hub"; starting?: boolean; kept?: Kept | null }>();   // `kept`: what the browser kept (scene, name, Debussy), or null (the lake); `starting`: a start, not a restart
defineEmits<{ retry: [] }>();
const { t } = useI18n();
// Checked again whatever the caller says: what reaches v-html is the lake or a scene wholly of the language.
const scene = computed(() => sceneOr(props.kept?.scene) ?? lake);
// The instance's name, else Debussy; the mention only with a name and a version (none without an instance).
const name = computed(() => props.kept?.name || null);
const who = computed(() => name.value ?? "Debussy");
const by = computed(() => (props.kept?.version ? t('shell.curtain.poweredBy', { version: props.kept.version.replace(/^v/i, "") }) : null));
const status = computed(() => (props.starting ? t('shell.curtain.starting', { name: who.value }) : t('shell.curtain.restarting', { name: who.value })));
const html = computed(() => curtainHtml(scene.value, { status: status.value, slow: t('shell.curtain.slow'), name: name.value, by: by.value, listen: { label: t('shell.curtain.listen'), where: t('shell.curtain.listenWhere') } }));
// The cold-start template (outside #__nuxt, in Nuxt's loader) is still there now, and Nuxt may take it out before the mount: its animations are read here,
// (their start times copied now: a removed element's animations are cancelled) and handed on at the mount. Nothing on the server, nor under reduced motion (no template, no animation).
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
