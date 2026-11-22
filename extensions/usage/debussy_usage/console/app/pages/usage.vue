<script setup lang="ts">
// Orchestrator: the page of the usage extension (ADR 0085). The state of the measure (kept days, since when), the digest of a window the
// Director chooses, « Effacer » (confirmed) and « Analyser »: the preview is the very text the server returned, and what is posted when it
// is confirmed is that string, nothing recomposed. Read on demand, never polled. The page says before the click why « Analyser » cannot.
definePageMeta({ crumbs: [{ label: tk("usage.title") }] });
const { t } = useI18n();
useHead({ title: () => t("usage.title") });
const api = useUsageApi();
const digest = ref<UsageDigest | null>(null);
const days = ref("7");
const failure = ref("");
const busy = ref(false);
const confirmingClear = ref(false);
const previewing = ref<string | null>(null);   // the text shown, and the one that will be sent
const why = (e: unknown) => String((e as { data?: { detail?: string } })?.data?.detail ?? (e as Error)?.message ?? e);

async function read() {
  try {
    digest.value = await api.digest(Number(days.value)).catch(() => api.digest(1));   // fewer than 7 days kept: the window falls back to one
    if (digest.value.days !== Number(days.value)) days.value = String(digest.value.days);
    failure.value = "";
  } catch (e) { failure.value = why(e); }
}
await read();
watch(days, () => { if (digest.value && Number(days.value) !== digest.value.days) void read(); });
const windows = computed(() => usageWindows(digest.value?.kept ?? 1).map((n) => ({ id: String(n), label: t("usage.windowDays", { n }) })));

async function clear() {
  busy.value = true;
  try { await api.clear(); confirmingClear.value = false; await read(); } catch (e) { failure.value = why(e); } finally { busy.value = false; }
}
async function send() {
  if (previewing.value === null || !digest.value) return;
  busy.value = true;
  try {
    const { card } = await api.analyse({ days: digest.value.days, markdown: previewing.value });
    previewing.value = null;
    await navigateTo(`/cards/${card}`);
  } catch (e) { failure.value = why(e); } finally { busy.value = false; }
}
</script>

<template>
  <AppPage>
    <template #title>{{ t("usage.title") }}</template>
    <template #meta>
      <BaseMeta v-if="digest">
        <span data-test="usage-meta">{{ digest.since ? t("usage.meta", { kept: digest.kept, since: digest.since }) : t("usage.metaEmpty", { kept: digest.kept }) }}</span>
        <span v-if="digest.board" data-test="usage-board">{{ t("usage.board", { board: digest.board }) }}</span>
        <span v-else data-test="usage-why">{{ digest.why }}</span>
      </BaseMeta>
    </template>
    <template #actions>
      <template v-if="digest">
        <span v-if="confirmingClear" class="usage-buttons">
          <UButton size="sm" color="neutral" icon="i-lucide-trash-2" :label="t('usage.clearConfirm')" :loading="busy" data-test="usage-clear-confirm" @click="clear" />
          <UButton size="sm" color="neutral" variant="ghost" :label="t('usage.keep')" data-test="usage-clear-keep" @click="confirmingClear = false" />
        </span>
        <UButton v-else size="sm" color="neutral" variant="outline" icon="i-lucide-trash-2" :label="t('usage.clear')" data-test="usage-clear" @click="confirmingClear = true" />
        <UButton size="sm" icon="i-lucide-sparkles" :label="t('usage.analyse')" :disabled="!!digest.why" :title="digest.why" data-test="usage-analyse" @click="previewing = digest.markdown" />
      </template>
    </template>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="usage-failure">{{ t("usage.failed", { why: failure }) }}</BaseNotice>
    <template v-if="digest">
      <div class="usage-bar"><BaseSegmented v-model="days" :options="windows" :label="t('usage.window')" /></div>
      <BaseFold name="usage-page-digest" :title="t('usage.digest')" icon="i-lucide-chart-no-axes-column">
        <div class="usage-digest" data-test="usage-digest"><BaseMarkdown :text="digest.markdown" /></div>
      </BaseFold>
    </template>
    <UModal :open="previewing !== null" :title="t('usage.previewTitle')" @update:open="(o: boolean) => { if (!o) previewing = null; }">
      <template #body>
        <p>{{ t("usage.previewHint") }}</p>
        <div class="usage-preview" data-test="usage-preview"><BaseMarkdown :text="previewing ?? ''" /></div>
        <div class="usage-buttons">
          <UButton :label="t('usage.send')" :loading="busy" data-test="usage-send" @click="send" />
          <UButton color="neutral" variant="ghost" :label="t('usage.cancel')" data-test="usage-cancel" @click="previewing = null" />
        </div>
      </template>
    </UModal>
  </AppPage>
</template>
