<script setup lang="ts">
// Region (ADR 0104 D3): reads through useCardDiff under `card-diff-<n>`, which the frieze's line reads too: one request answers both.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const now = useNow();
const { pull, codeless, files, sources, reading, selected, busy, failure, queue, sending, sendFailure, read, select, act, enqueue, send, discard, amend } = useCardDiff(() => props.card);
const { merging, merge } = useCardMerge(() => props.card, async () => { await read(); });
const band = useCardVerdictBand(() => props.card);
</script>

<template>
  <BaseEmpty v-if="codeless" data-test="card-changes-codeless">{{ t("card.changes.codeless") }}</BaseEmpty>
  <CardChanges
    v-else
    :now="now" :files="files" :sources="sources" :reading="reading" :selected="selected" :busy="busy" :failure="failure" :queue="queue" :sending="sending" :send-failure="sendFailure" :merging="merging"
    @reread="read" @select="select" @act="act" @comment="enqueue" @send="send" @discard="discard" @amend="amend" @merge="merge"
  >
    <template #publish><CardPublishRegion :key="pull()" :card="card" :pull="pull()" /></template>
    <template v-if="band.leads.value" #finish><CardVerdictLink :count="band.carried.value.going" @go="band.go" /></template>
  </CardChanges>
</template>
