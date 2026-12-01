<script setup lang="ts">
// The banner above both modes: how the board's file stands (reads, edited by hand, invalid, missing), since when its active definition holds, what is to be written anew (the
// migration, the former forms), and, while a draft waits, that the view shows the active definition, not it (the way to save it, or to go back to the file), and, if the file changed under it, that saving would overwrite that change (the way to take the file back). Presenter.
import type { BoardFamilyAlert, BoardHealth } from "../../utils/boardSettings";

const props = defineProps<{ health: BoardHealth; updated: string; busy: boolean; tally?: { families: number; set: number; default: number }; alerts?: BoardFamilyAlert[] }>();
defineEmits<{ save: []; reset: []; resume: []; goto: [family: string] }>();
const { t } = useI18n();
const label = useLabel();
const ALERT = { clone: tk("board.settings.alert.clone"), routine: tk("board.settings.alert.routine"), migration: tk("board.settings.alert.migration"), former: tk("board.settings.alert.former") } as const;
const { shortTime } = useFormat();
const statusText = computed(() => {
  const { status } = props.health;
  if (status === "same") return props.health.problem ? t("board.unreadable", { problem: props.health.problem }) : t("board.settings.health.same");
  if (status === "changed") return t("board.settings.health.changed");
  if (status === "invalid") return t("board.settings.health.invalid");
  return t("board.settings.health.missing");
});
</script>

<template>
  <section class="board-health" :data-tone="health.tone" data-test="board-health">
    <UIcon :name="health.tone === 'ok' ? 'i-lucide-circle-check' : health.tone === 'warn' ? 'i-lucide-triangle-alert' : 'i-lucide-file-warning'" class="icon-m" aria-hidden="true" />
    <div class="board-health__body">
      <p class="board-health__status" data-test="board-health-status" :role="health.tone === 'bad' ? 'alert' : undefined">
        {{ statusText }}<template v-if="health.problem && health.status !== 'same'"> — {{ health.problem }}</template>{{ " " }}
        <span class="board-health__since num">{{ t("board.settings.health.since", { when: shortTime(updated) }) }}</span>{{ " " }}
        <span v-if="tally" class="board-health__since num" data-test="board-health-tally">{{ t("board.settings.health.tally", { families: tally.families, set: tally.set, default: tally.default }) }}</span>
      </p>
      <p v-if="health.problem && health.status !== 'invalid' && health.tone === 'bad'" class="board-health__nolink" data-test="board-health-nolink">{{ t("board.settings.health.nolinkUnreadable") }}</p>
      <p v-else-if="health.refused" class="board-health__nolink" data-test="board-health-nolink">{{ t("board.settings.health.nolinkRefused", { reason: health.refused }) }}</p>
      <ul v-if="alerts?.length" class="board-health__alerts" data-test="board-health-alerts">
        <li v-for="(a, i) in alerts" :key="i">
          <button type="button" class="board-alert" :data-status="a.status" data-test="board-health-alert" :title="t('board.settings.health.goto')" @click="$emit('goto', a.family)">
            <UIcon :name="a.status === 'bad' ? 'i-lucide-circle-alert' : 'i-lucide-triangle-alert'" class="icon-s" aria-hidden="true" /><span>{{ label(ALERT[a.kind], { place: a.place }) }}</span>
          </button>
        </li>
      </ul>
      <div v-if="health.draft" class="board-health__draft" data-test="board-health-draft">
        <span>{{ t("board.settings.health.draft") }}</span>
        <UButton size="xs" :label="t('board.definition.save')" icon="i-lucide-save" :loading="busy" data-test="board-health-save" @click="$emit('save')" />
        <UButton size="xs" color="neutral" variant="ghost" :label="t('board.definition.reset')" data-test="board-health-reset" @click="$emit('reset')" />
      </div>
      <div v-if="health.stale" class="board-health__draft" role="alert" data-test="board-health-stale">
        <span>{{ t("board.settings.health.stale") }}</span>
        <UButton size="xs" color="neutral" variant="outline" :label="t('board.settings.health.resume')" icon="i-lucide-file-down" data-test="board-health-resume" @click="$emit('resume')" />
      </div>
      <div v-if="health.migration" data-test="board-health-migration">
        <p>{{ t("board.settings.health.migration") }}</p>
        <pre>{{ health.migration }}</pre>
      </div>
      <ul v-if="health.former.length" class="board-health__former" data-test="board-health-former">
        <li v-for="f in health.former" :key="f.place">
          <a v-if="boardFamilyOf(f.place)" :href="`#board-settings-${boardFamilyOf(f.place)}`" :title="t('board.settings.health.goto')" @click.prevent="$emit('goto', boardFamilyOf(f.place)!)"><code>{{ f.place }}</code></a><code v-else>{{ f.place }}</code> — {{ f.now ? t("board.settings.health.formerNow", { now: f.now }) : t("board.settings.health.formerRemove") }}</li>
      </ul>
    </div>
  </section>
</template>
