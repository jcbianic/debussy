<script setup lang="ts">
// Orchestrator: the page of the usage extension (ADR 0086). The state of the measure (kept days, since when), the digest of a window the
// Director chooses, drawn from its figures; « Effacer » (confirmed) and « Analyser… »: the preview is the very text the server returned, in plain
// text, and what is posted when it is confirmed is that string, nothing recomposed. Nothing is drawn that the text does not say; the text itself
// stays below, folded. Read on demand, never polled. The page says before the click why « Analyser… » cannot.
definePageMeta({ crumbs: [{ label: tk("usage.title") }] });
const { t } = useI18n();
const { lasting } = useFormat();
useHead({ title: () => t("usage.title") });
const api = useUsageApi();
const digest = ref<UsageDigest | null>(null);
const days = ref("7");
const failure = ref("");
const busy = ref(false);
const confirmingClear = ref(false);
const previewing = ref<string | null>(null);   // the text shown, and the one that will go in the card
const copied = ref(false);
const why = (e: unknown) => String((e as { data?: { detail?: string } })?.data?.detail ?? (e as Error)?.message ?? e);
const say = {
  visits: (n: number) => t("usage.visits", { n }, n),
  command: (total: number, key: number, palette: number) => t("usage.commandLabel", { total, key, palette }),
  surface: (sent: number, abandoned: number, pct: number) => t("usage.surfaceLabel", { sent, abandoned, pct }),
};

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

const figures = computed(() => digest.value?.figures ?? null);
const sum = (pick: (p: PageFigure) => number) => (figures.value?.pages ?? []).reduce((total, p) => total + pick(p), 0);
const tiles = computed(() => {
  const f = figures.value;
  if (!f) return [];
  const drafts = f.surfaces.reduce((n, s) => n + s.drafts, 0);
  const abandoned = f.surfaces.reduce((n, s) => n + s.abandoned, 0);
  const commands = f.commands.reduce((n, c) => n + c.key + c.palette, 0);
  const palette = f.commands.reduce((n, c) => n + c.palette, 0);
  return [
    { label: t("usage.tileActive"), value: lasting(sum((p) => p.active_ms) / 1000) },
    { label: t("usage.tileVisits"), value: sum((p) => p.visits) },
    { label: t("usage.tileDrafts"), value: t("usage.tileDraftsValue", { n: drafts, abandoned }) },
    { label: t("usage.tileCommands"), value: t("usage.tileCommandsValue", { n: commands, palette }) },
  ];
});
const byDay = computed(() => (figures.value?.by_day ?? []).map((d) => ({
  key: d.day, label: d.day, value: d.active_ms, text: lasting(d.active_ms / 1000),
  tip: t("usage.byDayTip", { active: lasting(d.active_ms / 1000), events: d.events }),
})));
const pageRows = computed(() => usagePageRows(figures.value?.pages ?? [], say, lasting));
const pageDetail = (name: string) => figures.value?.pages.find((p) => p.page === name);
const surfaces = computed(() => usageSurfaceRows(figures.value?.surfaces ?? [], say));
const surfaceDetail = (name: string) => {
  const s = figures.value?.surfaces.find((x) => x.surface === name);
  return s ? t("usage.surfaceDetail", { active: lasting(s.active_ms / 1000), asked: s.asked, accepted: s.accepted, files: s.files }) : "";
};
const commandRows = computed(() => usageCommandRows(figures.value?.commands ?? [], say));
const context = computed(() => {
  const f = figures.value;
  return f ? [usageSplit(t("usage.width"), f.widths), usageSplit(t("usage.rail"), f.rails), usageSplit(t("usage.lang"), f.langs)] : [];
});

async function clear() {
  busy.value = true;
  try { await api.clear(); confirmingClear.value = false; await read(); } catch (e) { failure.value = why(e); } finally { busy.value = false; }
}
async function entrust() {
  if (previewing.value === null || !digest.value) return;
  busy.value = true;
  try {
    const { card } = await api.analyse({ days: digest.value.days, markdown: previewing.value });
    previewing.value = null;
    await navigateTo(`/cards/${card}`);
  } catch (e) { failure.value = why(e); } finally { busy.value = false; }
}
async function copy() {
  copied.value = await copyText(digest.value?.markdown ?? "");
  if (copied.value) setTimeout(() => { copied.value = false; }, 1500);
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
        <UButton size="sm" icon="i-lucide-sparkles" :label="t('usage.analyse')" :disabled="!!digest.why" :title="digest.why || t('usage.analyseHint')" data-test="usage-analyse" @click="previewing = digest.markdown" />
      </template>
    </template>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="usage-failure">{{ t("usage.failed", { why: failure }) }}</BaseNotice>
    <template v-if="digest && figures">
      <div class="usage-bar"><BaseSegmented v-model="days" :options="windows" :label="t('usage.window')" /></div>
      <BaseNotice v-if="figures.capped" tone="warn" icon="i-lucide-triangle-alert" data-test="usage-capped">{{ t("usage.capped", { n: figures.capped }) }}</BaseNotice>
      <BaseTiles :tiles="tiles" data-test="usage-tiles" />
      <BaseEmpty v-if="!figures.events" data-test="usage-empty">{{ t("usage.empty") }}</BaseEmpty>
      <div v-else class="usage-sections" data-test="usage-digest">
        <section v-if="figures.days > 1" class="usage-section" data-test="usage-by-day">
          <h3 class="usage-section__title">{{ t("usage.byDay") }}</h3>
          <BaseBars :bars="byDay" :from="figures.first" :to="t('usage.utcDay', { day: figures.last })" :label="t('usage.byDayLabel')" />
        </section>
        <section class="usage-section" data-test="usage-pages">
          <h3 class="usage-section__title">{{ t("usage.pages") }}</h3>
          <ul class="usage-list">
            <li v-for="row in pageRows" :key="row.key" data-test="usage-page">
              <BaseDisclosure dense>
                <template #label><UsageBars :rows="[row]" inline mono /></template>
                <div v-if="pageDetail(row.key)" class="usage-detail">
                  <template v-if="pageDetail(row.key)!.clicked.length">
                    <h4>{{ t("usage.clicked") }}</h4>
                    <UsageBars :rows="usageClickRows(pageDetail(row.key)!.clicked)" mono />
                  </template>
                  <template v-if="pageDetail(row.key)!.blocks.length">
                    <h4>{{ t("usage.blocks") }}</h4>
                    <UsageBars :rows="usageBlockRows(pageDetail(row.key)!.blocks, say)" mono />
                  </template>
                  <p v-if="pageDetail(row.key)!.unnamed.length" class="usage-note">{{ t("usage.unnamed") }} : {{ pageDetail(row.key)!.unnamed.map((u) => `${u.role} ${u.n}`).join(", ") }}</p>
                  <template v-if="pageDetail(row.key)!.unseen.length">
                    <h4>{{ t("usage.unseen") }}</h4>
                    <ul class="usage-chips"><li v-for="w in pageDetail(row.key)!.unseen" :key="w">{{ w }}</li></ul>
                  </template>
                </div>
              </BaseDisclosure>
            </li>
          </ul>
        </section>
        <section v-if="surfaces.length" class="usage-section" data-test="usage-drafts">
          <h3 class="usage-section__title">{{ t("usage.drafts") }}</h3>
          <UsageBars :rows="surfaces" mono />
          <ul class="usage-notes"><li v-for="s in surfaces" :key="s.key"><b>{{ s.name }}</b> {{ surfaceDetail(s.key) }}</li></ul>
        </section>
        <section v-if="commandRows.length" class="usage-section" data-test="usage-commands">
          <h3 class="usage-section__title">{{ t("usage.commands") }}</h3>
          <UsageBars :rows="commandRows" mono />
        </section>
        <section v-if="figures.widths.length" class="usage-section" data-test="usage-context">
          <h3 class="usage-section__title">{{ t("usage.context") }}</h3>
          <UsageBars :rows="context" />
        </section>
        <BaseFold v-if="figures.never.length" name="usage-page-never" :title="t('usage.never', { n: figures.never.reduce((n, f) => n + f.words.length, 0) })" icon="i-lucide-mouse-pointer-click" :open="false">
          <div v-for="f in figures.never" :key="f.file" class="usage-never">
            <code>{{ f.file }}</code>
            <ul class="usage-chips"><li v-for="w in f.words" :key="w">{{ w }}</li></ul>
          </div>
        </BaseFold>
      </div>
      <BaseFold name="usage-page-raw" :title="t('usage.raw')" icon="i-lucide-file-text" :open="false">
        <p class="usage-note">{{ t("usage.rawHint") }}</p>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-copy" :label="copied ? t('usage.copied') : t('usage.copy')" data-test="usage-copy" @click="copy" />
        <pre class="usage-raw" data-test="usage-raw">{{ digest.markdown }}</pre>
      </BaseFold>
    </template>
    <UModal :open="previewing !== null" :title="t('usage.previewTitle')" @update:open="(o: boolean) => { if (!o) previewing = null; }">
      <template #body>
        <p>{{ t("usage.previewHint", { board: digest?.board ?? "" }) }}</p>
        <pre class="usage-raw" data-test="usage-preview">{{ previewing }}</pre>
        <div class="usage-buttons">
          <UButton :label="busy ? t('usage.confirming') : t('usage.confirm')" :loading="busy" data-test="usage-confirm" @click="entrust" />
          <UButton color="neutral" variant="ghost" :label="t('usage.cancel')" data-test="usage-cancel" @click="previewing = null" />
        </div>
      </template>
    </UModal>
  </AppPage>
</template>
