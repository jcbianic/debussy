<script setup lang="ts">
import type { HomeFailed, HomeScope, HomeThread, HomeThreadGroup, ThreadAct } from "~/utils/home";

const props = withDefaults(defineProps<{ group: HomeThreadGroup; above?: number; drawn?: number; scope: HomeScope; folded: boolean; composing?: string; fresh?: { session: string; card: number } | null; pulls?: Readonly<Record<number, string>>; drafts?: Readonly<Record<string, string>>; busy?: boolean; failed?: HomeFailed | null; current?: string }>(), { above: 0, drawn: Infinity, current: "", composing: "", fresh: null, pulls: () => ({}), drafts: () => ({}), busy: false, failed: null });
const emit = defineEmits<{ fold: [key: string]; open: [thread: HomeThread]; page: [thread: HomeThread]; act: [a: ThreadAct] }>();
const { t } = useI18n();
const { lasting } = useFormat();
const rows = computed(() => (props.drawn < props.group.rows.length ? props.group.rows.slice(0, props.drawn) : props.group.rows));   // down to where the list is drawn (Threads.vue)
const name = computed(() => props.group.board?.name ?? t("shell.home.threads.scope"));
const since = computed(() => lasting(Math.max(60, props.group.oldest * 60)));
const said = computed(() => {
  const n = props.group.count;
  const parts = [t("shell.home.hand.said", { label: name.value, n }, n)];
  if (props.group.late) parts.push(t("shell.home.hand.saidLate", { n: props.group.late }));
  if (props.group.hand) parts.push(t("shell.home.hand.saidHand", { n: props.group.hand, since: since.value }));
  return `${parts.join(", ")}.`;
});
</script>

<template>
  <section class="hand-group" :data-key="group.key" data-test="hand-group">
    <button type="button" class="hand-group__head" :aria-expanded="!folded" :aria-label="said" data-test="hand-group-head" @click="emit('fold', group.key)">
      <UIcon name="i-lucide-chevron-down" class="hand-group__chevron icon-s" />
      <BaseMark :icon="group.board ? (group.board.icon ? `i-lucide-${group.board.icon}` : 'i-lucide-layout-dashboard') : 'i-lucide-message-circle'" :tint="group.board?.color" />
      <span class="hand-group__name">{{ name }}</span>
      <span class="hand-group__count num" data-test="hand-group-count">{{ group.count }}</span>
      <span v-if="group.hand && scope === ''" class="hand-group__hand num" :title="t('shell.home.threads.hand')" data-test="hand-group-hand"><UIcon name="i-lucide-hand" class="icon-s" />{{ group.hand }}</span>
      <span v-if="group.late" class="hand-group__late num" :title="t('shell.home.threads.late')" data-test="hand-group-late"><UIcon name="i-lucide-alarm-clock" class="icon-s" />{{ group.late }}</span>
      <span v-if="group.hand" class="hand-group__oldest num" :title="t('shell.home.hand.oldest')" data-test="hand-group-oldest"><UIcon name="i-lucide-hourglass" class="icon-s" />{{ since }}</span>
    </button>
    <ul v-if="!folded" class="threads__list">
      <HomeThreadRow v-for="(th, i) in rows" :key="th.key" :thread="th" :far="above + i >= ROWS_AT_ONCE" :composing="composing === th.key" :fresh="homeIsFresh(th, fresh)" :pull="th.card ? pulls[th.card] : undefined" :busy="busy" :draft="drafts[th.key]" :failed="failed" :current="th.key === current" @open="emit('open', $event)" @page="emit('page', $event)" @act="emit('act', $event)" />
    </ul>
  </section>
</template>
