<script setup lang="ts">
// The end of a delegated run, told to who asked for it: who ended and how, the way to its session, and what it returned, folded. The message's own words are for the agent.
import type { Report } from "../../utils/chat";
defineProps<{ report: Report; who: string }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <div class="chat__report" data-test="report">
    <b>{{ t('session.report.ended', { who, status: sessionStatusLabel(report.status, tongue) }) }}</b>
    <SessionLink :session="report" />
    <details v-if="report.result" data-test="report-rest">
      <summary>{{ t('session.report.rest') }}</summary>
      <BaseMarkdown :text="report.result" />
    </details>
  </div>
</template>
