<script setup lang="ts">
// The banner above both modes: how the board's file stands (reads, edited by hand, invalid, missing), since when its active definition holds, what is to be written anew (the
// migration, the former forms), and, while a draft waits, that the view shows the active definition, not it (the way to save it, or to go back to the file). Presenter.
import type { BoardHealth } from "../../utils/boardSettings";

defineProps<{ health: BoardHealth; updated: string; busy: boolean }>();
defineEmits<{ save: []; reset: [] }>();
const { t } = useI18n();
const { shortTime } = useFormat();
</script>

<template>
  <section class="board-health" :data-tone="health.tone" data-test="board-health">
    <UIcon :name="health.tone === 'ok' ? 'i-lucide-circle-check' : health.tone === 'warn' ? 'i-lucide-triangle-alert' : 'i-lucide-file-warning'" class="icon-m" aria-hidden="true" />
    <div class="board-health__body">
      <p class="board-health__status" :role="health.tone === 'bad' ? 'alert' : undefined">
        {{ t(`board.settings.health.${health.status === "same" && health.problem ? "sameProblem" : health.status}`) }}<template v-if="health.problem && health.status === 'invalid'"> — {{ health.problem }}</template>{{ " " }}
        <span class="board-health__since num">{{ t("board.settings.health.since", { when: shortTime(updated) }) }}</span>
      </p>
      <div v-if="health.draft" class="board-health__draft" data-test="board-health-draft">
        <span>{{ t("board.settings.health.draft") }}</span>
        <UButton size="xs" :label="t('board.definition.save')" icon="i-lucide-save" :loading="busy" data-test="board-health-save" @click="$emit('save')" />
        <UButton size="xs" color="neutral" variant="ghost" :label="t('board.definition.reset')" data-test="board-health-reset" @click="$emit('reset')" />
      </div>
      <div v-if="health.migration" data-test="board-health-migration">
        <p>{{ t("board.settings.health.migration") }}</p>
        <pre>{{ health.migration }}</pre>
      </div>
      <ul v-if="health.former.length" class="board-health__former" data-test="board-health-former">
        <li v-for="f in health.former" :key="f.place"><code>{{ f.place }}</code> — {{ f.now ? t("board.settings.health.formerNow", { now: f.now }) : t("board.settings.health.formerRemove") }}</li>
      </ul>
    </div>
  </section>
</template>
