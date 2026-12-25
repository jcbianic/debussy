<script setup lang="ts">
// The preview is the very text the server returned; what « Analyser… » posts when confirmed is that string, nothing recomposed. Nothing is drawn that the text does not say.
definePageMeta({ crumbs: [{ label: tk("usage.title") }] });
const { t, locale } = useI18n();
useHead({ title: () => t("usage.title") });
const api = useUsageApi();
const why = (e: unknown) => String((e as { data?: { detail?: string } })?.data?.detail ?? (e as Error)?.message ?? e);
const digestOf = (days: number) => api.digest(days).catch(() => api.digest(1));   // fewer than 7 days kept: the window falls back to one
// The first comes with the page: read by hand in the setup, the browser asked again for what the server had read, and drew another when a visit had been recorded in between.
// Asked again while it fails, and by the console in a page the browser takes from its own copy (Back): the answer is drawn, unless the page itself asked for one since.
const first = usePolledRead("usage-digest", () => digestOf(7), { outside: true, fresh: true, when: (d) => d === undefined });
await first.ready;
const digest = ref(first.data.value ?? null);
const days = ref(String(digest.value?.days ?? 7));
const draw = (d: UsageDigest) => { digest.value = d; days.value = String(d.days); };
const asked = ref(0);   // by the page itself: what it asked last is what it draws
watch(first.data, (d) => { if (d && !asked.value) draw(d); });
const refused = ref("");   // why a gesture failed
const failure = computed(() => refused.value || (first.error.value && !asked.value ? why(first.error.value) : ""));
const busy = ref(false);
const confirmingClear = ref(false);
const previewing = ref<UsageDigest | null>(null);
const copied = ref(false);
const say = useUsageSay();

/** The digest it draws: none if it fails, or if another is asked meanwhile. */
async function read() {
  const mine = ++asked.value;
  try {
    const d = await digestOf(Number(days.value));
    if (mine !== asked.value) return null;
    draw(d);
    refused.value = "";
    return d;
  } catch (e) { if (mine === asked.value) refused.value = why(e); return null; }
}
async function preview() { previewing.value = await read(); }   // read at the press: the page may be drawn on an old one
watch(days, () => { if (digest.value && Number(days.value) !== digest.value.days) void read(); });
const windows = computed(() => usageWindows(digest.value?.kept ?? 1).map((n) => ({ id: String(n), label: t("usage.windowDays", { n }) })));

const figures = computed(() => digest.value?.figures ?? null);
const totals = computed(() => usageTotals(figures.value ?? { pages: [], commands: [], surfaces: [] }));
const hours = (s: number) => usageHours(s * 1000);
const pageRows = computed(() => usagePageRows(figures.value?.pages ?? [], say, hours));
const pageDetail = (name: string) => figures.value?.pages.find((p) => p.page === name);
const surfaceDetail = (name: string) => {
  const s = figures.value?.surfaces.find((x) => x.surface === name);
  return s ? t("usage.surfaceDetail", { active: usageHours(s.active_ms), asked: s.asked, accepted: s.accepted, files: s.files }) : "";
};
const surfaces = computed(() => usageSurfaceRows(figures.value?.surfaces ?? [], say).map((row) => ({ ...row, more: surfaceDetail(row.key) })));
const commandRows = computed(() => usageCommandRows(figures.value?.commands ?? [], say));
const context = computed(() => {
  const f = figures.value;
  return f ? [usageSplit(t("usage.width"), f.widths), usageSplit(t("usage.rail"), f.rails), usageSplit(t("usage.lang"), f.langs)] : [];
});
const beforeTrace = computed(() => !!digest.value?.since && !!figures.value?.by_day.some((d) => d.day < digest.value!.since!));
const day = (iso: string) => new Intl.DateTimeFormat(locale.value, { timeZone: "UTC", day: "numeric", month: "short" }).format(new Date(`${iso}T00:00:00Z`));

async function clear() {
  busy.value = true;
  try { await api.clear(); confirmingClear.value = false; await read(); } catch (e) { refused.value = why(e); } finally { busy.value = false; }
}
async function entrust() {
  if (!previewing.value) return;
  busy.value = true;
  try {
    const { card } = await api.analyse({ days: previewing.value.days, markdown: previewing.value.markdown });
    previewing.value = null;
    await navigateTo(`/cards/${card}`);
  } catch (e) { refused.value = why(e); } finally { busy.value = false; }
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
        <UButton size="sm" icon="i-lucide-sparkles" :label="t('usage.analyse')" :disabled="!!digest.why" :title="digest.why || t('usage.analyseHint')" data-test="usage-analyse" @click="preview" />
      </template>
    </template>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="usage-failure">{{ t("usage.failed", { why: failure }) }}</BaseNotice>
    <template v-if="digest && figures">
      <div class="usage-bar"><BaseSegmented v-model="days" :options="windows" :label="t('usage.window')" /></div>
      <BaseNotice v-if="figures.capped" tone="warn" icon="i-lucide-triangle-alert" data-test="usage-capped">{{ t("usage.capped", { n: figures.capped }) }}</BaseNotice>
      <BaseEmpty v-if="!figures.events" data-test="usage-empty">{{ t("usage.empty") }}</BaseEmpty>
      <div v-else class="usage-sections" data-test="usage-digest">
        <div class="usage-panel" role="region" :aria-label="t('usage.pages')">
          <UsageSection v-if="figures.days > 1" :title="t('usage.byDay')" data-test="usage-by-day">
            <template #figure><b class="num">{{ usageHours(totals.active_ms) }}</b> {{ t("usage.activeTotal") }}</template>
            <UsageDays :days="figures.by_day" :since="digest.since" :from="day(figures.first)" :to="t('usage.utcDay', { day: day(figures.last) })" :label="t('usage.byDayLabel')" />
            <template v-if="beforeTrace" #legend><span><i class="usage-key" data-fill="before" />{{ t("usage.beforeTrace") }}</span></template>
          </UsageSection>
          <UsageSection :title="t('usage.pages')" data-test="usage-pages">
            <template #figure>
              <span><b class="num">{{ totals.visits }}</b> {{ t("usage.visitWord", totals.visits) }}</span>
              <span v-if="figures.days <= 1"><b class="num">{{ usageHours(totals.active_ms) }}</b> {{ t("usage.activeTotal") }}</span>
            </template>
            <ul class="usage-list">
              <li v-for="row in pageRows" :key="row.key" data-test="usage-page">
                <BaseDisclosure dense>
                  <template #label><UsageBars class="usage-bars--pages" :rows="[row]" inline mono /></template>
                  <div v-if="pageDetail(row.key)" class="usage-detail">
                    <div v-if="pageDetail(row.key)!.blocks.length || pageDetail(row.key)!.unseen.length">
                      <h3>{{ t("usage.blocks") }}</h3>
                      <UsageBars class="usage-bars--blocks" :rows="usageBlockRows(pageDetail(row.key)!.blocks, say, usageHours, pageDetail(row.key)!.unseen)" mono />
                    </div>
                    <div v-if="pageDetail(row.key)!.clicked.length">
                      <h3>{{ t("usage.clicked") }}</h3>
                      <UsageBars class="usage-bars--clicks" :rows="usageClickRows(pageDetail(row.key)!.clicked)" mono />
                    </div>
                    <p v-if="pageDetail(row.key)!.unnamed.length" class="usage-note">{{ t("usage.unnamed") }} : {{ pageDetail(row.key)!.unnamed.map((u) => `${u.role} ${u.n}`).join(", ") }}</p>
                  </div>
                </BaseDisclosure>
              </li>
            </ul>
            <template #legend>
              <span><i class="usage-key" data-fill="solid" />{{ t("usage.scale") }}</span>
              <span><svg width="12" height="16" viewBox="0 0 12 16" aria-hidden="true"><rect class="usage-depth__page" x=".5" y=".5" width="11" height="15" rx="1.5" /><rect class="usage-depth__read" x="2" y="2" width="8" height="8.4" rx=".5" /></svg>{{ t("usage.depthKey") }}</span>
              <span><i class="usage-key" data-fill="unseen" />{{ t("usage.unseenRow") }}</span>
            </template>
          </UsageSection>
        </div>
        <div v-if="surfaces.length || commandRows.length" class="usage-duo">
          <div v-if="surfaces.length" class="usage-panel" role="region" :aria-label="t('usage.drafts')">
            <UsageSection :title="t('usage.drafts')" data-test="usage-drafts">
              <template #figure><b class="num">{{ totals.drafts }}</b> {{ t("usage.draftsHead", { abandoned: t("usage.abandoned", { n: totals.abandoned }, totals.abandoned) }) }}</template>
              <UsageBars class="usage-bars--surfaces" :rows="surfaces" mono />
              <template #legend><span><i class="usage-key" data-fill="solid" />{{ t("usage.legendSent") }}</span><span><i class="usage-key" data-fill="hatch" />{{ t("usage.legendAbandoned") }}</span></template>
            </UsageSection>
          </div>
          <div v-if="commandRows.length" class="usage-panel" role="region" :aria-label="t('usage.commands')">
            <UsageSection :title="t('usage.commands')" data-test="usage-commands">
              <template #figure><b class="num">{{ totals.commands }}</b> {{ t("usage.commandsHead", { palette: totals.palette }) }}</template>
              <UsageBars class="usage-bars--commands" :rows="commandRows" mono />
              <template #legend><span><i class="usage-key" data-fill="solid" />{{ t("usage.legendKey") }}</span><span><i class="usage-key" data-fill="hatch" />{{ t("usage.legendPalette") }}</span></template>
            </UsageSection>
          </div>
        </div>
        <div v-if="figures.widths.length" class="usage-panel" role="region" :aria-label="t('usage.context')">
          <UsageSection :title="t('usage.context')" data-test="usage-context">
            <template #figure>{{ totals.visits }} {{ t("usage.visitsOf") }}</template>
            <div class="usage-ctx"><UsageSplit v-for="row in context" :key="row.key" :row="row" /></div>
          </UsageSection>
        </div>
      </div>
      <div class="usage-panel usage-panel--folds">
        <BaseFold v-if="figures.events && figures.never.length" name="usage-page-never" :title="t('usage.never', { n: figures.never.reduce((n, f) => n + f.words.length, 0) })" icon="i-lucide-mouse-pointer-click" :open="false">
          <div class="usage-never">
            <template v-for="f in figures.never" :key="f.file">
              <code>{{ f.file }}</code>
              <ul class="usage-chips"><li v-for="w in f.words" :key="w">{{ w }}</li></ul>
            </template>
          </div>
        </BaseFold>
        <BaseFold name="usage-page-raw" :title="t('usage.raw')" icon="i-lucide-file-text" :open="false">
          <p class="usage-note">{{ t("usage.rawHint") }}</p>
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-copy" :label="copied ? t('usage.copied') : t('usage.copy')" data-test="usage-copy" @click="copy" />
          <pre class="usage-raw" data-test="usage-raw">{{ digest.markdown }}</pre>
        </BaseFold>
      </div>
    </template>
    <UModal :open="previewing !== null" :title="t('usage.previewTitle')" @update:open="(o: boolean) => { if (!o) previewing = null; }">
      <template #body>
        <p>{{ t("usage.previewHint", { board: digest?.board ?? "" }) }}</p>
        <pre class="usage-raw" data-test="usage-preview">{{ previewing?.markdown }}</pre>
        <div class="usage-buttons">
          <UButton :label="busy ? t('usage.confirming') : t('usage.confirm')" :loading="busy" data-test="usage-confirm" @click="entrust" />
          <UButton color="neutral" variant="ghost" :label="t('usage.cancel')" data-test="usage-cancel" @click="previewing = null" />
        </div>
      </template>
    </UModal>
  </AppPage>
</template>
