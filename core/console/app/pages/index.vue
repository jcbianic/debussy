<script setup lang="ts">
import type { HomeThread, ThreadAct } from "~/utils/home";

definePageMeta({ crumbs: [{ label: tk("shell.home.title") }], reads: () => { const cards = cardReads(), instance = instanceReads(); return [cards.awaiting(), cards.stats(), instance.conversations(), instance.setup()]; } });   // the layout holds all of them but the last (useHome)
const { t } = useI18n();
useHead({ title: () => t("shell.home.title") });
const home = useHome();
const now = useNow();
const clock = () => now.value;   // one getter for the page's life: a tick draws the page no more (utils: useNow)
const pile = useThreadPile({ groups: () => home.threadView.value.groups, folded: () => home.folded.value, threads: () => home.threads.value, gone: () => home.hold.value?.gone ?? {}, filter: () => [home.scope.value, home.types.value] });
watch(() => pile.at.value !== null, home.reading);   // the order stands while one is read
const env = browserReframeEnv();
// A small screen: the reading takes the list's place.
const alone = ref(false);
useHead({ htmlAttrs: { "data-alone": () => (pile.at.value && alone.value ? "" : undefined) } });   // for the shell's button alone: the head is written after the page, whose own `data-alone` comes with what it draws
let left = 0;   // the height the list was at
let unfollow = () => {};
const open = (thread: HomeThread) => {
  if (!home.openThread(thread)) return;
  const show = () => pile.show(thread.key);
  if (alone.value) void openAlone(show, env).then((was) => { left = was; });
  else void openInPlace(thread.key, show, env);
};
const step = (by: 1 | -1) => void stepInView(() => pile.at.value, () => pile.step(by), env);
const pressStep = (by: 1 | -1) => { home.moved(); step(by); };   // from the pane, the pointer on its button
const hide = () => {
  const key = pile.at.value;
  if (!key) return;
  const close = () => { raiseList(); pile.hide(); };
  if (alone.value) void backToList(key, left, close, env);
  else void openInPlace(key, close, env, false).then(() => env.focusRow(key));
};
const escape = (e: KeyboardEvent) => { if (pile.at.value && readingEscapes(e)) hide(); };
onMounted(() => { window.addEventListener("keydown", escape); unfollow = followAlone(() => document.getElementById("main"), (narrow) => { alone.value = narrow; }); });
onBeforeUnmount(() => { window.removeEventListener("keydown", escape); unfollow(); });
// A closing from a row and from the reading go the same way.
const close = (thread: HomeThread, outcome: "done" | "dropped") => home.close(thread, outcome, () => pile.closed(thread.key, outcome));
const act = (a: ThreadAct) => {
  if (a.act === "close") return close(a.thread, a.outcome);
  // While one is read the rows' fields are folded: a conversation is relaunched from the reading's.
  if (a.act === "relaunch" && !a.thread.card && pile.at.value) return open(a.thread);
  return home.act(a);
};
const review = (key: string) => void stepInView(() => pile.at.value, () => pile.show(key), env);
const { bound } = useKeyboard();
const keys = computed(() => ({ prev: bound.value.find((c) => c.id === "thread.prev")?.keys ?? [], next: bound.value.find((c) => c.id === "thread.next")?.keys ?? [] }));
useCommands(() => ({ "thread.next": pile.place.value?.next ? () => step(1) : undefined, "thread.prev": pile.place.value?.prev ? () => step(-1) : undefined }));   // j / k, while one is read
const board = computed(() => home.threadView.value.groups.find((g) => g.board && g.board.id === pile.current.value?.board)?.board ?? null);
const welcome = useWelcomeNote();
await home.arrived();
</script>

<template>
  <AppPage :data-alone="pile.at.value && alone ? '' : undefined">
    <template #title>{{ $t('shell.home.title') }}</template>
    <template #meta><span v-if="home.title.value" class="num" data-test="home-total">{{ home.title.value }}</span></template>
    <div class="home" :data-read="pile.at.value ? (alone ? 'alone' : '') : undefined">
      <HomeWelcome v-model:open="welcome" />
      <HomeBand :band="home.band.value" :health="home.health.value" :filter="home.filter.value" :loading="home.loading.value" @filter="home.pick">
        <template #demand><UButton icon="i-lucide-plus" :label="$t('shell.home.demand.open')" size="sm" data-test="home-demand-open" @click="home.openDemand()" /></template>
      </HomeBand>
      <component :is="home.setup" v-if="home.setup" mode="home" />
      <template v-if="!home.fresh.value">
        <div class="home__body">
          <HomeThreads :view="home.threadView.value" :scope="home.scope.value" :types="home.types.value" :read="home.listRead.value" :folded="home.folded.value" :notices="home.listNotices.value" :composing="home.composing.value" :fresh="home.made.value" :pulls="home.pulls.value" :drafts="home.drafts.value" :busy="home.answering.value" :failed="home.failed.value" :current="pile.at.value ?? ''"
                       @pointermove="home.pointer" @pointerdown="home.pointer" @pointerleave="home.pointer"
                       @scope="home.setScope" @type="home.toggleType" @types="home.allTypes" @fold="home.fold" @open="open" @page="home.pageThread" @act="act" />
          <div class="home__side">
            <HomeBoards :lines="home.boardLines.value" :read="home.boardsRead.value" :unfolded="home.unfolded.value" :clock="clock" :answering="home.answering.value" @unfold="home.unfold" @reply="home.answer" @resume="home.resumeBoard" />
          </div>
          <HomeThreadPane v-if="pile.current.value && pile.place.value && home.conversation" class="home__read" :thread="pile.current.value" :place="pile.place.value" :region="home.conversation" :board="board" :keys="keys" :last="pile.last.value" :draft="home.drafts.value[pile.current.value.key]" :busy="home.answering.value" :failed="home.failed.value"
                          @step="pressStep" @hide="hide" @review="review" @close="(outcome) => close(pile.current.value!, outcome)" @draft="(text) => act({ act: 'draft', thread: pile.current.value!, text })" @send="(text) => act({ act: 'send', thread: pile.current.value!, text })" />
        </div>
        <HomeAwaiting v-if="!home.calm.value || home.answered.value.length" :groups="home.groups.value" :items="home.items.value" :cards="home.cards.value" :attention="home.attention.value" :clock="clock" :relaunching="home.relaunching.value" :refused-at="home.refusedAt.value" :answered="home.answered.value" :answering="home.answering.value" @relaunch="home.relaunch()" @reply="home.answer" @retell="home.retell" />
      </template>
    </div>
  </AppPage>
</template>
