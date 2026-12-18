<script setup lang="ts">
// A group of « À toi » (card 563): the header of a working board (or of « Hors board »), a button that folds it, and the rows under it unless it is folded. The header shows its figures even folded
// (the count, the late ones, the longest wait), and says them whole to a screen reader. The fold is the Home's (`folded`); this only says it. Presenter.
import type { HomeHandGroup as HandGroupData, HomeThread, ThreadAct } from "~/utils/home";

const props = withDefaults(defineProps<{ group: HandGroupData; folded: boolean; composing?: string; fresh?: { session: string; card: number } | null; pulls?: Readonly<Record<number, string>>; busy?: boolean; failure?: string }>(), { composing: "", fresh: null, pulls: () => ({}), busy: false, failure: "" });
const emit = defineEmits<{ fold: [key: string]; open: [thread: HomeThread]; page: [thread: HomeThread]; act: [a: ThreadAct] }>();
const { t } = useI18n();
const { lasting } = useFormat();
const name = computed(() => props.group.board?.name ?? t("shell.home.threads.scope"));
const since = computed(() => lasting(Math.max(60, props.group.oldest * 60)));
const said = computed(() => {
  const n = props.group.rows.length;
  return props.group.late ? t("shell.home.hand.saidLate", { label: name.value, n, late: props.group.late, since: since.value }, n) : t("shell.home.hand.said", { label: name.value, n, since: since.value }, n);
});
</script>

<template>
  <section class="hand-group" :data-key="group.key" data-test="hand-group">
    <button type="button" class="hand-group__head" :aria-expanded="!folded" :aria-label="said" data-test="hand-group-head" @click="emit('fold', group.key)">
      <UIcon name="i-lucide-chevron-down" class="hand-group__chevron icon-s" />
      <BaseMark :icon="group.board ? (group.board.icon ? `i-lucide-${group.board.icon}` : 'i-lucide-layout-dashboard') : 'i-lucide-message-circle'" :tint="group.board?.color" />
      <span class="hand-group__name">{{ name }}</span>
      <span class="hand-group__count num" data-test="hand-group-count">{{ group.rows.length }}</span>
      <span v-if="group.late" class="hand-group__late num" :title="t('shell.home.threads.late')" data-test="hand-group-late"><UIcon name="i-lucide-alarm-clock" class="icon-s" />{{ group.late }}</span>
      <span class="hand-group__oldest num" :title="t('shell.home.hand.oldest')" data-test="hand-group-oldest"><UIcon name="i-lucide-hourglass" class="icon-s" />{{ since }}</span>
    </button>
    <ul v-if="!folded" class="threads__list">
      <HomeThreadRow v-for="th in group.rows" :key="th.key" :thread="th" grouped :composing="composing === th.key" :fresh="homeIsFresh(th, fresh)" :pull="th.card ? pulls[th.card] : undefined" :busy="busy" :failure="failure" @open="emit('open', $event)" @page="emit('page', $event)" @act="emit('act', $event)" />
    </ul>
  </section>
</template>
