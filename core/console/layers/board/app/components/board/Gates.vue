<script setup lang="ts">
// The Gates of a board, in its rail (card 544): how many cards are receivable (✓), a pill per reason counting cards, then a line per card
// held, with its pills (no figure), « au travail » when the Director is talking with its handler, and who has the hand. The core judged
// (`boardGates` counts cards); this presents and emits `open`.
import { BOARD_GATE_KINDS, type BoardGateKind, type BoardGates } from "../../utils/boardGates.ts";

defineProps<{ gates: BoardGates }>();
const emit = defineEmits<{ open: [id: number] }>();
const { t } = useI18n();
const ICON: Record<BoardGateKind, string> = { missing: "i-lucide-file-x", stale: "i-lucide-message-square", question: "i-lucide-circle-help", talk: "i-lucide-message-circle" };
const kind = (k: BoardGateKind, n: number) => ({ missing: t("board.gates.kind.missing", n), stale: t("board.gates.kind.stale", n), question: t("board.gates.kind.question", n), talk: t("board.gates.kind.talk", n) })[k];
void BOARD_GATE_KINDS;
</script>

<template>
  <div class="board-gates" data-test="board-gates">
    <div class="board-gates__tally" data-test="board-gates-tally">
      <span class="board-gates__chip" data-kind="ok" :title="t('board.gates.ok', gates.ok.length)" data-test="board-gates-ok"><UIcon name="i-lucide-check" aria-hidden="true" />{{ gates.ok.length }}<span class="sr-only"> {{ t("board.gates.ok", gates.ok.length) }}</span></span>
      <span v-for="p in gates.tally" :key="p.kind" class="board-gates__chip" :data-kind="p.kind" :title="kind(p.kind, p.n)" :data-test="`board-gates-${p.kind}`"><UIcon :name="ICON[p.kind]" aria-hidden="true" />{{ p.n }}<span class="sr-only"> {{ kind(p.kind, p.n) }}</span></span>
    </div>
    <ul class="board-gates__rows">
      <li v-for="r in gates.rows" :key="r.id" data-test="board-gates-row">
        <button type="button" class="board-gates__card" @click="emit('open', r.id)">
          <span class="board-gates__id">#{{ r.id }}</span><span class="board-gates__title">{{ r.title }}</span>
        </button>
        <span class="board-gates__meta">
          <span v-for="k in r.kinds" :key="k" class="board-gates__chip board-gates__chip--bare" :data-kind="k" :title="kind(k, 1)"><UIcon :name="ICON[k]" aria-hidden="true" /><span class="sr-only">{{ kind(k, 1) }}</span></span>
          <span v-if="r.talk" class="board-gates__work" data-test="board-gates-work">{{ t("board.gates.work") }}</span>
          <span class="board-gates__hand" :data-you="r.you || undefined">{{ t("board.gates.hand") }} <b>{{ r.hands.map((h) => (h === "director" ? t("board.gates.hands.director") : t("board.gates.hands.handler"))).join(", ") }}</b></span>
        </span>
      </li>
      <li v-if="gates.ok.length" class="board-gates__ok" data-test="board-gates-ok-row"><UIcon name="i-lucide-check" aria-hidden="true" /><span>{{ t("board.gates.ok", gates.ok.length) }}</span><span class="board-gates__nums">{{ gates.ok.map((n) => `#${n}`).join(" · ") }}</span></li>
    </ul>
  </div>
</template>
