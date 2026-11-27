<script setup lang="ts">
// The gestures of a thread, in a menu ⋯ at the end of its row: open it, open its page, relaunch it (when it failed), open its pull request (a learning that has one), rule on it (a card at the
// Director's hand: the verdict is taken on its page) and close it, done or dropped (a conversation only: a card is closed by its board). It decides nothing: it emits the gesture. It says it opened
// (`opened`) so that the Home reads what it needs once (the card's pull request), and `pull` is that address ("" none, undefined not read). Presenter: the Home acts.
import type { HomeThread } from "~/utils/home";

const props = defineProps<{ thread: HomeThread; pull?: string }>();
const emit = defineEmits<{ open: []; page: []; relaunch: []; pull: []; decide: []; close: [outcome: "done" | "dropped"]; opened: [] }>();
const { t } = useI18n();
const shown = ref(false);
const toggle = () => { shown.value = !shown.value; if (shown.value) emit("opened"); };
const choose = (done: () => void) => { shown.value = false; done(); };
const page = computed(() => !!(props.thread.session || props.thread.card));
const closable = computed(() => !props.thread.card && props.thread.state !== "closed");
</script>

<template>
  <span class="thread__menu" @keydown.esc="shown = false">
    <button type="button" class="icon-btn" aria-haspopup="menu" :aria-expanded="shown" :aria-label="t('shell.home.threads.menu.label', { title: thread.title })" data-test="thread-menu" @click="toggle"><UIcon name="i-lucide-ellipsis" class="icon-s" /></button>
    <div v-if="shown" class="menu" role="menu">
      <button type="button" role="menuitem" data-act="open" @click="choose(() => emit('open'))"><UIcon name="i-lucide-message-circle" class="icon-s" />{{ t('shell.home.threads.menu.open') }}<small>{{ t('shell.home.threads.menu.click') }}</small></button>
      <button v-if="page" type="button" role="menuitem" data-act="page" @click="choose(() => emit('page'))"><UIcon name="i-lucide-external-link" class="icon-s" />{{ t('shell.home.threads.menu.page') }}<small>{{ t('shell.home.threads.menu.metaClick') }}</small></button>
      <button v-if="thread.state === 'failed'" type="button" role="menuitem" data-act="relaunch" @click="choose(() => emit('relaunch'))"><UIcon name="i-lucide-rotate-ccw" class="icon-s" />{{ t('shell.home.threads.menu.relaunch') }}</button>
      <button v-if="thread.type === 'learning' && pull" type="button" role="menuitem" data-act="pull" @click="choose(() => emit('pull'))"><UIcon name="i-lucide-git-pull-request" class="icon-s" />{{ t('shell.home.threads.menu.pull') }}</button>
      <button v-if="thread.card && thread.state === 'director'" type="button" role="menuitem" data-act="decide" @click="choose(() => emit('decide'))"><UIcon name="i-lucide-gavel" class="icon-s" />{{ t('shell.home.threads.menu.decide') }}</button>
      <template v-if="closable">
        <hr>
        <div class="menu__label">{{ t('shell.home.threads.menu.close') }}</div>
        <button type="button" role="menuitem" data-act="close-done" @click="choose(() => emit('close', 'done'))"><UIcon name="i-lucide-check" class="icon-s" />{{ t('shell.home.threads.menu.done') }}</button>
        <button type="button" role="menuitem" data-act="close-dropped" @click="choose(() => emit('close', 'dropped'))"><UIcon name="i-lucide-x" class="icon-s" />{{ t('shell.home.threads.menu.dropped') }}</button>
      </template>
    </div>
  </span>
</template>
