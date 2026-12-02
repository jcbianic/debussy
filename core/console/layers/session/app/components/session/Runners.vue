<script setup lang="ts">
// The runners of the register, one line each: the Hub's (the siège, the shared work) and the Directors' machines, by name, with their Director,
// protocol and last beat; a silent or retired one says since when. Presenter: the register says who is absent (`absent`), the rows only show it;
// an id is an address, copied and never read (ADR 0076).
import type { RunnerView } from "../../utils/sessions";

defineProps<{ runners: RunnerView[] }>();
defineEmits<{ copy: [id: string] }>();
const { t } = useI18n();
const { shortTime } = useFormat();

/** What a line says of a runner's presence: gone, silent (with since when) or present. */
const state = (r: RunnerView) => (r.retired_at ? "retired" : r.absent ? "silent" : "present");
const heard = (r: RunnerView) => (r.seen_at ? t("session.runners.heard", { when: shortTime(r.seen_at) }) : t("session.runners.never"));
const presence = (r: RunnerView) => ({
  retired: () => t("session.runners.retired", { when: shortTime(r.retired_at) }),
  silent: () => t("session.runners.silent", { when: shortTime(r.seen_at || r.joined_at) }),
  present: () => t("session.runners.present"),
})[state(r)]();
</script>

<template>
  <ul class="sess-runners">
    <li v-for="r in runners" :key="r.id" class="sess-runners__row" data-test="runner" :data-runner="r.id">
      <b>{{ r.id ? r.name : t('session.runners.hub') }}</b>
      <span>{{ r.id ? r.director : t('session.runners.shared') }}</span>
      <BasePill :tone="state(r) === 'present' ? 'ok' : 'warn'" outline data-test="runner-state" :data-state="state(r)">{{ presence(r) }}</BasePill>
      <small v-if="r.id">{{ heard(r) }} · {{ t('session.runners.protocol', { n: r.protocol }) }}</small>
      <BaseCopyId v-if="r.id" :id="r.id" @copy="$emit('copy', $event)" />
    </li>
  </ul>
</template>
