<script setup lang="ts">
// The keepers of a task steward, a line each (status, what it is doing, the cards it keeps, its cost): a click chooses it, which filters the queue
// and picks who is talked to, and a second click lets the filter go. Presenter: the page holds the choice.
import type { BoardStewardState } from "../../utils/boardStewards";

defineProps<{ entry: BoardStewardState; chosen: string; target: string; now: number }>();
defineEmits<{ choose: [name: string] }>();
const { t } = useI18n();
const line = (m: BoardStewardState, k: BoardStewardState["keepers"][number]) => {
  const status = boardKeeperStatus(m, k);
  if (status === "off") return t("board.keepers.off");
  if (status === "running") return k.last_card ? t("board.keepers.handling", { card: t("board.stewards.cardNo", { n: k.last_card }) }) : t("board.keepers.working");
  if (status === "failed") return t("board.keepers.failed");
  return k.last_said ? t("board.keepers.restSaid", { said: k.last_said }) : t("board.keepers.rest");
};
</script>

<template>
  <ul class="steward-keepers" data-test="steward-keepers">
    <li v-for="k in entry.keepers" :key="k.name">
      <button type="button" class="steward-keeper" :aria-pressed="chosen === k.name" :data-test="`steward-keeper-${k.name}`" @click="$emit('choose', k.name)">
        <span class="steward-dot" :data-status="boardKeeperStatus(entry, k)" />
        <span class="steward-keeper__text"><b>{{ k.name }}</b><small>{{ line(entry, k) }}</small></span>
        <span class="steward-keeper__figures">
          <span>{{ t('board.keepers.cards', { n: k.cards.length }, k.cards.length) }}</span><span>{{ usd(k.cost_usd) }}</span>
          <UIcon v-if="target === k.name" name="i-lucide-message-square" class="icon-s" :title="t('board.keepers.talkingTo')" />
        </span>
      </button>
    </li>
  </ul>
</template>
