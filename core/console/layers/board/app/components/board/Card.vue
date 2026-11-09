<script setup lang="ts">
// A card on its board, as the brick computed it (ADR 0022). Unfolded: a band says what it is doing and since when (late, when it has
// awaited the Director longer than its board allows), its title leads to its page, one message says what matters, a fixed skeleton
// gives its number, its time, what its sessions cost and how many are at work, its board's artifacts say what was deposited, and its
// foot offers the one useful gesture (decide, relaunch, start or open) beside its moves. Folded: one line. It decides nothing: the
// activity arrives computed, its words come from utils/boards.ts; it emits a move, a relaunch, a fold. A stray (at a state its board
// does not declare) shows its state, which no lane names.
import type { BoardArtifactType, BoardPlaced } from "../../utils/boards";

const props = withDefaults(defineProps<{
  placed: BoardPlaced; state: string; artifacts: BoardArtifactType[]; now: number; busy: boolean; folded: boolean; stray?: boolean;
}>(), { stray: false });
const emit = defineEmits<{ move: [card: number, to: string]; relaunch: [card: number]; fold: [card: number] }>();
const card = computed(() => props.placed.card);
const a = computed(() => props.placed.activity);
const look = computed(() => boardActivity(a.value.word));
const label = computed(() => look.value.label || props.state);
const message = computed(() => boardMessage(props.placed, props.now));
const deposits = computed(() => boardDeposits(props.artifacts, a.value));
const path = computed(() => boardCardPath(card.value.board, card.value.id));
function pick(e: Event) {
  const select = e.target as HTMLSelectElement;
  if (select.value) emit("move", card.value.id, select.value);
  select.value = "";
}
</script>

<template>
  <article class="board-card" :data-activity="a.word" :data-late="a.late || undefined" :data-folded="folded || undefined" data-test="board-card">
    <div v-if="folded" class="board-card__row">
      <NuxtLink :to="path" class="board-card__title board-link" :title="card.title">{{ card.title }}</NuxtLink>
      <span class="board-card__signals" data-test="board-card-signals">
        <span v-if="a.word === 'awaits'" class="board-card__pip" role="img" aria-label="À toi" />
        <span v-else-if="a.word === 'running'" class="board-card__live num" :title="label"><span class="board-card__led" />{{ a.active }}</span>
        <UIcon v-else :name="look.icon" class="icon-s" :aria-label="label" />
        <span class="num">{{ boardCost(a) }}</span>
      </span>
      <button type="button" class="board-card__fold" aria-expanded="false" :aria-label="`Déplier la carte ${card.id}`" @click="emit('fold', card.id)">
        <UIcon name="i-lucide-chevron-down" class="icon-m" />
      </button>
    </div>
    <template v-else>
      <div class="board-card__band" data-test="board-card-band">
        <span v-if="a.word === 'running'" class="board-card__led" />
        <UIcon v-else :name="look.icon" class="icon-s" />
        <b>{{ label }}</b>
        <span v-if="a.late" class="board-card__late">en retard</span>
        <span class="board-card__since num">{{ boardSince(a, now) }}</span>
        <button type="button" class="board-card__fold" aria-expanded="true" :aria-label="`Replier la carte ${card.id}`" @click="emit('fold', card.id)">
          <UIcon name="i-lucide-chevron-up" class="icon-m" />
        </button>
      </div>
      <NuxtLink :to="path" class="board-card__title board-link">{{ card.title }}</NuxtLink>
      <p v-if="message" class="board-card__message" :data-kind="message.kind" data-test="board-card-message">
        {{ message.text }}
        <NuxtLink v-if="a.word === 'failed' && a.orchestrator" :to="`/sessions/${encodeURIComponent(a.orchestrator)}`" class="board-link">voir {{ a.orchestrator }}</NuxtLink>
        <small v-if="message.when">{{ message.when }}</small>
      </p>
      <p class="board-card__skeleton" data-test="board-card-skeleton">
        <span class="num">n° {{ card.id }}</span>
        <span v-if="stray" class="num" data-test="board-card-state">{{ state }}</span>
        <span class="num" title="Temps de la carte"><UIcon name="i-lucide-hourglass" class="icon-s" />{{ boardTime(placed, now) }}</span>
        <span class="num" title="Coût de ses sessions, sous-sessions comprises"><UIcon name="i-lucide-coins" class="icon-s" />{{ boardCost(a) }}</span>
        <span class="num" title="Ses sessions au travail"><UIcon name="i-lucide-users" class="icon-s" />{{ a.active || "—" }}</span>
      </p>
      <p v-if="deposits.length" class="board-card__deposits" data-test="board-card-deposits">
        <span v-for="x in deposits" :key="x.id" class="board-card__deposit" :data-none="!x.count || undefined">
          <UIcon name="i-lucide-paperclip" class="icon-s" />{{ x.label }}{{ x.count > 1 ? ` · ${x.count}` : x.count ? "" : " —" }}
        </span>
      </p>
      <div class="board-card__foot">
        <button v-if="look.act === 'relaunch' || look.act === 'start'" type="button" class="board-card__cell" data-kind="relaunch" :disabled="busy" data-test="board-relaunch" @click="emit('relaunch', card.id)">
          <UIcon :name="look.act === 'start' ? 'i-lucide-play' : 'i-lucide-rotate-ccw'" class="icon-s" />{{ look.act === "start" ? "Démarrer" : "Relancer" }}
        </button>
        <NuxtLink v-else-if="look.act === 'open'" :to="path" class="board-card__cell"><UIcon name="i-lucide-arrow-up-right" class="icon-s" />Ouvrir</NuxtLink>
        <select class="board-card__cell board-move" :disabled="busy || !boardCanMove(placed)" :aria-label="`Déplacer la carte ${card.id}`" data-test="board-move" @change="pick">
          <option value="">déplacer vers…</option>
          <option v-for="m in placed.moves" :key="m.state" :value="m.state" :disabled="!!m.refused" :title="m.refused || undefined">{{ boardMoveText(m) }}</option>
        </select>
        <NuxtLink v-if="look.act === 'decide'" :to="path" class="board-card__cell" data-kind="you" data-test="board-decide"><UIcon name="i-lucide-gavel" class="icon-s" />Trancher</NuxtLink>
      </div>
    </template>
  </article>
</template>
