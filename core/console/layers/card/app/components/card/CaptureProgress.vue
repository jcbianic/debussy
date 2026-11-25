<script setup lang="ts">
// The bar of the walk through a version's captures, docked at the foot of the viewer (`--sk-docked`, opaque): where one is (« Config n / N » and its name),
// ‹ ›, a clickable segment for each config grouped by key, the end step « Revue », the count of what the walk says (marks, and those waiting to be sent),
// and « Terminer la revue (n) ». `pos` is the step shown, `rows.length` being « Tout vu », where the button goes. A segment is full when its state is sent,
// hatched when a mark waits in the buffer. Presenter: it asks to go to a step (`go`) and to send (`send`).
import type { CardStepRow } from "../../utils/cards";
const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ rows: readonly CardStepRow[]; pos: number; count: number; to: string; busy: boolean; failure: string }>();
const emit = defineEmits<{ go: [pos: number]; send: [summary: string] }>();
const seen = computed(() => props.pos >= props.rows.length);
const here = computed(() => props.rows[props.pos]);
const groups = computed(() => props.rows.reduce<{ key: string; label: string; rows: CardStepRow[] }[]>((all, r) => {
  const last = all[all.length - 1];
  if (last?.key === r.key) last.rows.push(r);
  else all.push({ key: r.key, label: r.keyLabel, rows: [r] });
  return all;
}, []));
const tally = computed(() => cardStepsTally(props.rows.map((r) => r.state)));
const said = (r: CardStepRow) => `${r.pos + 1}. ${r.keyLabel} · ${r.where} — ${cardStepSaid(r.state, tongue.value)}`;
</script>

<template>
  <nav class="card-progress" :aria-label="t('card.captures.progress')" data-test="card-progress">
    <span class="card-progress__nav">
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-left" :aria-label="t('card.captures.previous')" :disabled="pos <= 0" data-test="card-progress-prev" @click="emit('go', pos - 1)" />
      <span class="card-progress__where" data-test="card-progress-where">
        <template v-if="seen"><b><span class="card-progress__long">{{ t("card.captures.seen") }}</span><span class="card-progress__short">{{ t("card.captures.seenShort") }}</span></b></template>
        <template v-else><b class="num"><span class="card-progress__long">{{ t("card.captures.config", { n: pos + 1, of: rows.length }) }}</span><span class="card-progress__short" data-test="card-progress-short">{{ t("card.captures.configShort", { n: pos + 1, of: rows.length }) }}</span></b><small>{{ here?.keyLabel }} · {{ here?.where }}</small></template>
      </span>
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-right" :aria-label="pos === rows.length - 1 ? t('card.captures.seen') : t('card.captures.nextConfig')" :disabled="seen" data-test="card-progress-next" @click="emit('go', pos + 1)" />
    </span>
    <span class="card-progress__track">
      <ol class="card-progress__steps">
        <li v-for="g in groups" :key="g.key" class="card-progress__group">
          <span class="card-progress__key">{{ g.label }}</span>
          <span class="card-progress__segs">
            <button
              v-for="r in g.rows" :key="r.pos" type="button" class="card-seg" :data-mark="r.state.mark || undefined" :data-pending="r.state.pending || r.state.note || undefined"
              :aria-current="r.pos === pos ? 'step' : 'false'" :aria-label="said(r)" :title="said(r)" :data-test="`card-seg-${r.pos}`" @click="emit('go', r.pos)"
            />
          </span>
        </li>
        <li class="card-progress__group">
          <span class="card-progress__key">{{ t("card.captures.review") }}</span>
          <span class="card-progress__segs">
            <button type="button" class="card-seg card-seg--end" :aria-current="seen ? 'step' : 'false'" :aria-label="t('card.captures.seenWhy')" :title="t('card.captures.seenWhy')" data-test="card-seg-end" @click="emit('go', rows.length)"><UIcon name="i-lucide-check" class="icon-s" /></button>
          </span>
        </li>
      </ol>
      <span class="card-progress__tally num" data-test="card-tally">
        <span data-mark="conform">{{ t("card.captures.tallyOk", { n: tally.conform }, tally.conform) }}</span> · <span data-mark="adjust">{{ t("card.captures.tallyAdjust", { n: tally.adjust }) }}</span> · <span>{{ t("card.captures.tallyNone", { n: tally.none }) }}</span><template v-if="tally.pending"> · <span class="card-progress__wait">{{ t("card.captures.tallyWait", { n: tally.pending }) }}</span></template>
      </span>
    </span>
    <span class="card-progress__count num" data-test="card-feedback-count">{{ t("card.captures.feedback", { n: count }, count) }}</span>
    <CardReviewFinish v-if="!seen" class="card-progress__finish" :count="count" :to="to" :sending="busy" :failure="failure" @send="(summary) => emit('send', summary)" />
  </nav>
</template>
