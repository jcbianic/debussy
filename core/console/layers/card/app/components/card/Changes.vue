<script setup lang="ts">
// A card's branch changes in two columns: the files by repository, the open file's diff. The handler holds the open file (`selected`) and how the files are read (`reading`); this draws them.
import type { CardDiffBy, CardDiffContents } from "../../utils/cardDiffContents";
import type { CardDiffAct, CardDiffFocus } from "../../utils/cardDiffMove";
import { cardPullWord, type CardChange, type CardDiffSource, type CardReviewComment } from "../../utils/cards.ts";

const { t } = useI18n();
const label = useLabel();
const props = defineProps<{ reading?: { contents: CardDiffContents; by: CardDiffBy; filter: string; focus?: CardDiffFocus | null }; files: readonly CardChange[] | null; sources?: readonly CardDiffSource[]; selected?: CardChange | null; busy?: boolean; failure?: string; queue?: readonly CardReviewComment[]; sending?: boolean; sendFailure?: string; merging?: boolean; now: number }>();
const emit = defineEmits<{ reread: []; select: [key: string]; act: [a: CardDiffAct]; comment: [c: CardReviewComment]; send: []; discard: [index: number]; amend: [index: number, text: string, files: File[]]; merge: [artifact: number] }>();
const contents = computed(() => props.reading?.contents ?? cardDiffContents(props.files ?? [], props.sources ?? [], { by: "module", filter: "", toggled: new Set(), queue: props.queue ?? [], seen: () => false }));
const by = computed(() => props.reading?.by ?? "module");
const filter = computed(() => props.reading?.filter ?? "");
const open = computed(() => props.selected ?? contents.value.order[0]?.change ?? props.files?.[0] ?? null);
const next = computed(() => (open.value ? cardDiffMove(contents.value, { open: open.value }, { unseen: true }).to : null));
const isSeen = computed(() => !!open.value && contents.value.every.some((e) => e.change === open.value && e.seen));
const rank = computed(() => ({ at: contents.value.order.findIndex((e) => e.change === open.value), of: contents.value.order.length }));
const BY_LABEL = { module: tk("card.changes.byModule"), nature: tk("card.changes.byNature"), folder: tk("card.changes.byFolder") };
const options = computed(() => CARD_DIFF_BY.map((id) => ({ id, label: label(BY_LABEL[id]) })));
const shut = ref(false);   // under 1100 px the list folds under its head; wider, it is always open
const nothing = computed(() => !!filter.value.trim() && !contents.value.sections.some((x) => x.groups.length));
const pulled = computed(() => (props.sources ?? []).flatMap((x) => { const p = x.pulls.find((y) => y.read); return p ? [{ key: x.repository, name: x.repository_name || t("card.changes.instance"), pull: p, state: cardPullWord(p.state, t) }] : []; }));
const lacking = computed(() => contents.value.sections.some((x) => x.source.missing));
const unread = computed(() => cardDiffUnread(props.sources ?? []));
const blind = computed(() => unread.value.length > 0 && !props.files?.length);   // no file reads: zero would say an empty diff
const WHY = { head: tk("card.changes.blind.head"), base: tk("card.changes.blind.base"), clone: tk("card.changes.blind.clone") };
const why = computed(() => { const s = unread.value[0]; return s && s.missing ? { text: label(WHY[s.missing]), pull: unread.value.map(cardDiffPull).find((p) => !!p) } : null; });
</script>

<template>
  <div class="card-changes" data-test="card-changes">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <BaseEmpty v-else-if="!files">{{ busy ? t("card.changes.reading") : t("card.changes.unread") }}</BaseEmpty>
    <BaseEmpty v-else-if="!sources?.length">{{ t("card.changes.noRepository") }}</BaseEmpty>
    <div v-else class="card-changes__cols">
      <div class="card-changes__side" :aria-label="t('card.changes.summary')" data-test="card-summary">
        <div class="card-summary__head" :data-shut="shut || undefined">
          <p class="card-summary__total" data-test="card-summary-total"><b>{{ blind ? t("card.changes.totalUnread") : t("card.changes.total", { n: contents.files }, contents.files) }}</b><span v-if="!blind" class="num"><i class="card-add">+{{ contents.added }}</i> <i class="card-del">−{{ contents.removed }}</i></span>
            <span v-if="contents.files" class="card-summary__seen num" :title="t('card.changes.seenProgress', { seen: contents.seen, n: contents.files }, contents.seen)" :data-done="(contents.seen === contents.files && !unread.length) || undefined" data-test="card-summary-seen"><UIcon :name="contents.seen === contents.files && !unread.length ? 'i-lucide-circle-check' : 'i-lucide-eye-off'" aria-hidden="true" />{{ contents.seen }}/{{ contents.files }}</span>
            <button type="button" class="card-summary__fold" :aria-expanded="!shut" :aria-label="shut ? t('card.changes.summaryOpen') : t('card.changes.summaryShut')" data-test="card-summary-fold" @click="shut = !shut"><UIcon :name="shut ? 'i-lucide-chevron-down' : 'i-lucide-chevron-up'" aria-hidden="true" /></button></p>
          <p v-if="pulled.length" class="card-summary__pulls" data-test="card-summary-pulls">
            <button v-for="x in pulled" :key="x.key" type="button" class="card-summary__pull" :aria-label="t('card.changes.pullFold', { repo: x.name, n: x.pull.number, state: x.state })" @click="shut = false">{{ x.name }} <UIcon :name="CARD_PULL_ICON[x.pull.state] ?? CARD_PULL_ICON.open!" class="icon-s pull-icon" :data-state="x.pull.state || undefined" /><b class="num">#{{ x.pull.number }}</b><UIcon name="i-lucide-chevron-down" class="icon-s" aria-hidden="true" /></button>
          </p>
          <BaseSegmented :model-value="by" :options="options" :label="t('card.changes.by')" @update:model-value="(b) => emit('act', { by: b })" />
          <UInput :model-value="filter" icon="i-lucide-search" size="sm" autocomplete="off" :placeholder="t('card.changes.filter')" :aria-label="t('card.changes.filter')" data-test="card-summary-filter" @update:model-value="(q) => emit('act', { filter: String(q ?? '') })" />
        </div>
        <div class="card-summary__list" :data-shut="shut || undefined">
          <p v-if="nothing" class="card-summary__none" data-test="card-summary-none">{{ t("card.changes.filterNone") }} <button type="button" class="card-repo__reread" data-test="card-summary-clear" @click="emit('act', { filter: '' })">{{ t("card.changes.filterClear") }}</button></p>
          <template v-for="x in contents.sections" :key="x.source.repository">
            <CardChangeRepo :source="x.source" :now="now" :busy="busy" :merging="merging" @reread="emit('reread')" @merge="(a) => emit('merge', a)" />
            <CardChangeFiles v-if="x.groups.length" :groups="x.groups" :by="by" :selected="open" @select="(k) => emit('select', k)" @act="(a) => emit('act', a)" />
          </template>
        </div>
        <CardChangeQueue :queue="queue ?? []" :present="(p) => contents.every.some((e) => e.change.path === p)" :sending="sending" :failure="sendFailure" @send="emit('send')" @goto="(i) => emit('act', { move: { queued: i } })" @discard="(i) => emit('discard', i)" @amend="(i, t, f) => emit('amend', i, t, f)"><template #publish><slot name="publish" /></template><template #finish><slot name="finish" /></template></CardChangeQueue>
      </div>
      <CardChangeDiff v-if="open" :file="open" :queued="queue" :seen="isSeen" :next="next" :rank="rank" :focus="reading?.focus" @act="(a) => emit('act', a)" @comment="(c) => emit('comment', c)" @amend="(i, t, f) => emit('amend', i, t, f)" @discard="(i) => emit('discard', i)" />
      <BaseNotice v-else-if="why" tone="warn" icon="i-lucide-triangle-alert" class="card-changes__blind" data-test="card-changes-blind">
        <span data-test="card-changes-why">{{ why.text }}</span>
        <span class="card-changes__outs">
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('card.changes.reread')" :loading="busy" data-test="card-changes-reread" @click="emit('reread')" />
          <UButton v-if="why.pull" :to="why.pull.url" target="_blank" rel="noopener" size="xs" color="neutral" variant="outline" icon="i-lucide-external-link" :label="t('card.changes.onPull', { n: why.pull.number })" data-test="card-changes-pull" />
        </span>
      </BaseNotice>
      <BaseEmpty v-else-if="lacking">{{ t("card.changes.nothing") }}</BaseEmpty>
    </div>
  </div>
</template>
