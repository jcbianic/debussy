<script setup lang="ts">
// « Boards »: each working board on one line of figures, as the brick counted them (`/cards/stats`): the hand for what waits for the
// Director, which unfolds those cards to be answered in place, then what runs, what waits in line, what failed (shown only when something did) and what was
// delivered over 7 days. A paused board says so and offers to resume; a board that no longer reads says so in place of its figures; a read that failed
// says so and never reads as « no board »; no working board offers where to define one. Presenter: the lines, the clock and what is unfolded come from the Home.
import type { HomeBoardLine, HomeRead } from "~/utils/home";
import type { AskReply } from "~/utils/receipt";

const props = withDefaults(defineProps<{ lines: readonly HomeBoardLine[]; read: HomeRead; unfolded: readonly string[]; now: number; answering?: boolean }>(), { answering: false });
const emit = defineEmits<{ unfold: [board: string]; reply: [card: number, reply: AskReply]; resume: [board: string] }>();
const { t } = useI18n();
const { lasting } = useFormat();
const open = (l: HomeBoardLine) => props.unfolded.includes(l.board.id);
</script>

<template>
  <section class="home-boards" :aria-label="t('shell.home.boards.title')" data-test="home-boards">
    <header class="home-boards__head"><h2>{{ t('shell.home.boards.title') }}</h2></header>
    <BaseNotice v-if="read === 'failed'" tone="bad" icon="i-lucide-circle-alert" data-test="home-boards-failed">{{ t('shell.home.boards.failed') }}</BaseNotice>
    <p v-else-if="read === 'loading'" class="home-quiet" data-test="home-boards-loading">{{ t('shell.home.loading') }}</p>
    <p v-else-if="!lines.length" class="home-quiet" data-test="home-boards-none">
      {{ t('shell.home.boards.none') }}
      <NuxtLink to="/instance/boards" class="home-calm__go" data-test="home-boards-define"><UIcon name="i-lucide-kanban" class="icon-s" /> {{ t('shell.home.boards.define') }}</NuxtLink>
    </p>
    <ul v-else class="home-boards__list">
      <li v-for="l in lines" :key="l.board.id" class="home-board" :data-paused="l.line.paused || undefined" :data-test="`home-board-${l.board.id}`">
        <div class="home-board__line">
          <NuxtLink :to="`/boards/${l.board.id}`" class="home-board__name" :data-test="`home-board-${l.board.id}-name`">
            <BaseMark :icon="l.board.icon ? `i-lucide-${l.board.icon}` : 'i-lucide-layout-dashboard'" :tint="l.board.color" />{{ l.board.name }}
          </NuxtLink>
          <span v-if="l.line.problem" class="home-board__stats" data-tone="bad" :title="l.line.problem" :data-test="`home-board-${l.board.id}-problem`">
            <UIcon name="i-lucide-circle-alert" class="icon-s" />{{ t('shell.home.boards.unreadable') }}
          </span>
          <span v-else class="home-board__stats">
            <BasePill v-if="l.line.paused" tone="warn" :data-test="`home-board-${l.board.id}-paused`">{{ t('shell.home.boards.paused') }}</BasePill>
            <button v-if="l.line.awaiting" type="button" class="home-board__hand" :aria-expanded="open(l)" :title="t('shell.home.boards.unfold', { n: l.line.awaiting })" :data-test="`home-board-${l.board.id}-hand`" @click="emit('unfold', l.board.id)">
              <UIcon name="i-lucide-hand" class="icon-s" /><span class="num">{{ l.line.awaiting }}</span>
            </button>
            <span v-else class="home-board__stat" data-zero :title="t('shell.home.boards.awaiting')" :data-test="`home-board-${l.board.id}-awaiting`"><UIcon name="i-lucide-hand" class="icon-s" /><span class="num">0</span></span>
            <span class="home-board__stat" :data-zero="!l.line.running || undefined" :title="t('shell.home.boards.running')" :data-test="`home-board-${l.board.id}-running`"><UIcon name="i-lucide-play" class="icon-s" /><span class="num">{{ l.line.running }}</span></span>
            <span class="home-board__stat" :data-zero="!l.line.queued || undefined" :title="t('shell.home.boards.queued')" :data-test="`home-board-${l.board.id}-queued`"><UIcon name="i-lucide-pause" class="icon-s" /><span class="num">{{ l.line.queued }}</span></span>
            <span v-if="l.line.failed" class="home-board__stat" data-tone="bad" :title="t('shell.home.boards.failedCards')" :data-test="`home-board-${l.board.id}-failed`"><UIcon name="i-lucide-circle-alert" class="icon-s" /><span class="num">{{ l.line.failed }}</span></span>
            <span class="home-board__stat" :data-zero="!l.line.delivered_7d || undefined" :title="t('shell.home.boards.delivered')" :data-test="`home-board-${l.board.id}-delivered`"><UIcon name="i-lucide-check" class="icon-s" /><span class="num">{{ l.line.delivered_7d }}</span></span>
          </span>
        </div>
        <div v-if="l.line.paused && !l.line.problem" class="home-board__note">
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-play" :label="t('shell.home.boards.resume')" :data-test="`home-board-${l.board.id}-resume`" @click="emit('resume', l.board.id)" />
        </div>
        <ul v-if="open(l) && l.cards.length" class="home-board__cards" :aria-label="t('shell.home.boards.cards', { name: l.board.name })">
          <li v-for="a in l.cards" :key="a.card.id" class="home-board__card" :data-late="a.late || undefined" :data-test="`home-card-${a.card.id}`">
            <span class="home-row__text"><b>{{ a.card.title }}</b><span class="num">{{ t('shell.home.since', { id: a.card.id, span: lasting(cardAge(a.since, now)) }) }}</span><span v-if="a.why" data-test="home-card-why">{{ a.why }}</span></span>
            <NuxtLink :to="cardPath(a.card)" class="home-row__go" data-test="home-card-see">{{ t('shell.home.answers.see', { id: a.card.id }) }} <UIcon name="i-lucide-arrow-right" class="icon-s" /></NuxtLink>
            <template v-if="a.word === 'asks'">
              <BaseQuestion v-for="w in a.waiting" :key="w.id" :line="w" :busy="answering" @reply="(r) => emit('reply', a.card.id, r)" />
            </template>
          </li>
        </ul>
      </li>
    </ul>
    <p v-if="read === 'ok' && lines.length" class="home-boards__legend">
      <span><UIcon name="i-lucide-hand" class="icon-s" />{{ t('shell.home.boards.awaiting') }}</span>
      <span><UIcon name="i-lucide-play" class="icon-s" />{{ t('shell.home.boards.running') }}</span>
      <span><UIcon name="i-lucide-pause" class="icon-s" />{{ t('shell.home.boards.queued') }}</span>
      <span><UIcon name="i-lucide-check" class="icon-s" />{{ t('shell.home.boards.delivered') }}</span>
    </p>
  </section>
</template>
