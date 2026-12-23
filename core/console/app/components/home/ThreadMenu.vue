<script setup lang="ts">
import type { HomeThread } from "~/utils/home";

const props = defineProps<{ thread: HomeThread; pull?: string }>();
const emit = defineEmits<{ open: []; page: []; relaunch: []; pull: []; decide: []; opened: [] }>();
const { t } = useI18n();
const shown = ref(false);
const toggle = () => { shown.value = !shown.value; if (shown.value) emit("opened"); };
const choose = (done: () => void) => { shown.value = false; done(); };
// Open, the menu takes Échap for itself: the page reads it as the reading's end.
const escape = (e: KeyboardEvent) => { if (!shown.value) return; e.preventDefault(); e.stopPropagation(); shown.value = false; };
const page = computed(() => !!(props.thread.session || props.thread.card));
</script>

<template>
  <span class="thread__menu" @keydown.esc="escape">
    <button type="button" class="icon-btn" aria-haspopup="menu" :aria-expanded="shown" :aria-label="t('shell.home.threads.menu.label', { title: thread.title })" data-test="thread-menu" @click="toggle"><UIcon name="i-lucide-ellipsis" class="icon-s" /></button>
    <div v-if="shown" class="menu" role="menu">
      <button type="button" role="menuitem" data-act="open" @click="choose(() => emit('open'))"><UIcon name="i-lucide-message-circle" class="icon-s" />{{ t('shell.home.threads.menu.open') }}<small>{{ t('shell.home.threads.menu.click') }}</small></button>
      <button v-if="page" type="button" role="menuitem" data-act="page" @click="choose(() => emit('page'))"><UIcon name="i-lucide-external-link" class="icon-s" />{{ t('shell.home.threads.menu.page') }}<small>{{ t('shell.home.threads.menu.metaClick') }}</small></button>
      <button v-if="thread.state === 'failed'" type="button" role="menuitem" data-act="relaunch" @click="choose(() => emit('relaunch'))"><UIcon name="i-lucide-rotate-ccw" class="icon-s" />{{ t('shell.home.threads.menu.relaunch') }}</button>
      <button v-if="thread.type === 'learning' && pull" type="button" role="menuitem" data-act="pull" @click="choose(() => emit('pull'))"><UIcon name="i-lucide-git-pull-request" class="icon-s" />{{ t('shell.home.threads.menu.pull') }}</button>
      <button v-if="thread.card && thread.state === 'director'" type="button" role="menuitem" data-act="decide" @click="choose(() => emit('decide'))"><UIcon name="i-lucide-gavel" class="icon-s" />{{ t('shell.home.threads.menu.decide') }}</button>
    </div>
  </span>
</template>
