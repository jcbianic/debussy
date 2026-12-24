<script setup lang="ts">
// Docked at the foot of the viewer (`--sk-docked`, opaque). `pos` equal to `rows.length` is « Tout vu » (« Choix vu » when the choice sets `aside` some); a row set aside has no place and no segment. The `finish` slot is where the send button goes. On the contact sheet (`sheet`) it keeps the count and the send, no navigation nor segments. Presenter: asks to go to a step (`go`) and to send (`send`).
import type { CardStepRow } from "../../utils/cardCaptures";
const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ rows: readonly CardStepRow[]; pos: number; tally: { conform: number; adjust: number; none: number; pending: number }; aside: number; closed?: boolean; sheet?: boolean }>();
const emit = defineEmits<{ go: [pos: number] }>();
const seen = computed(() => props.pos >= props.rows.length);
const single = computed(() => props.rows.length === 1 && !seen.value && !props.aside);   // one capture has no way to go: its foot is what ends the review, alone
const here = computed(() => props.rows[props.pos]);
const counted = computed(() => props.rows.filter((r) => !r.aside));
const place = computed(() => (seen.value ? "✓" : here.value?.aside ? "–" : counted.value.indexOf(here.value!) + 1));
const endWord = computed(() => (props.aside ? t("card.captures.chosenSeen") : t("card.captures.seen")));
const endWhy = computed(() => (props.aside ? t("card.captures.chosenSeenWhy") : t("card.captures.seenWhy")));
const groups = computed(() => counted.value.reduce<{ key: string; rows: CardStepRow[] }[]>((all, r) => {
  const last = all[all.length - 1];
  if (last?.key === r.key) last.rows.push(r);
  else all.push({ key: r.key, rows: [r] });
  return all;
}, []));
const keys = computed(() => cardCaptureKeyRows(counted.value));
const said = (r: CardStepRow) => `${counted.value.indexOf(r) + 1}. ${r.keyLabel} · ${r.where} — ${cardStepSaid(r.state, tongue.value)}`;

const listing = ref(false);
const track = ref<HTMLElement | null>(null);
const listButton = ref<{ $el?: HTMLElement } | null>(null);
function fade() {
  const el = track.value;
  if (!el) return;
  el.style.setProperty("--sk-fade-l", el.scrollLeft > 2 ? "28px" : "0px");
  el.style.setProperty("--sk-fade-r", el.scrollLeft + el.clientWidth < el.scrollWidth - 2 ? "28px" : "0px");
}
function current() {
  track.value?.querySelector<HTMLElement>('[aria-current="step"]')?.scrollIntoView?.({ inline: "nearest", block: "nearest" });
  fade();
}
onMounted(current);
watch(() => props.pos, () => nextTick(current), { flush: "post" });
watch(() => props.rows.length, () => nextTick(fade));
function choose(pos: number) { listing.value = false; emit("go", pos); }
function close() { listing.value = false; nextTick(() => (listButton.value?.$el ?? (listButton.value as unknown as HTMLElement | null))?.focus?.()); }
</script>

<template>
  <nav class="card-progress" data-foot-bar :data-sheet="sheet || undefined" :aria-label="t('card.captures.progress')" data-test="card-progress">
    <template v-if="!sheet">
    <span v-if="!single" class="card-progress__nav">
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-left" :aria-label="t('card.captures.previous')" :disabled="pos <= 0" data-test="card-progress-prev" @click="emit('go', pos - 1)" />
      <span class="card-progress__pos num" data-test="card-progress-pos">{{ seen ? "✓" : t("card.captures.configAt", { at: place, of: counted.length }) }}</span>
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-chevron-right" :aria-label="pos === rows.length - 1 ? endWord : t('card.captures.nextConfig')" :disabled="seen" data-test="card-progress-next" @click="emit('go', pos + 1)" />
      <UPopover v-model:open="listing" :content="{ side: 'top', align: 'start', sideOffset: 8 }">
        <UButton ref="listButton" size="xs" color="neutral" variant="ghost" icon="i-lucide-list" :aria-label="t('card.captures.keysList')" :aria-expanded="listing" aria-haspopup="dialog" :title="t('card.captures.keysList')" data-test="card-progress-list" />
        <template #content>
          <CardCaptureKeys v-if="listing" :keys="keys" :current="here?.key ?? ''" @go="choose" @close="close" />
        </template>
      </UPopover>
    </span>
    <span v-if="!single" class="card-progress__where" data-test="card-progress-where">
      <template v-if="seen"><b>{{ endWord }}</b><small>{{ t("card.captures.seenBefore") }}</small></template>
      <template v-else><b>{{ here?.keyLabel }}</b><small>{{ here?.aside ? t("card.captures.asideWhere", { where: here.where }) : here?.where }}</small></template>
    </span>
    <span v-if="!single" ref="track" class="card-progress__track" @scroll.passive="fade">
      <ol class="card-progress__steps">
        <li v-for="g in groups" :key="g.key" class="card-progress__group" :style="{ flexGrow: g.rows.length }">
          <button
            v-for="r in g.rows" :key="r.pos" type="button" class="card-seg" :data-mark="r.state.mark || undefined" :data-pending="r.state.pending || r.state.note || undefined"
            :aria-current="r.pos === pos ? 'step' : 'false'" :aria-label="said(r)" :title="said(r)" :data-test="`card-seg-${r.pos}`" @click="emit('go', r.pos)"
          />
        </li>
        <li class="card-progress__group card-progress__group--end">
          <button type="button" class="card-seg card-seg--end" :aria-current="seen ? 'step' : 'false'" :aria-label="endWhy" :title="endWhy" data-test="card-seg-end" @click="emit('go', rows.length)"><UIcon name="i-lucide-check" class="icon-s" /></button>
        </li>
      </ol>
    </span>
    </template>
    <span v-if="!closed && !single" class="card-progress__tally num" data-test="card-tally">
      <span data-mark="conform" :data-n="tally.conform"><span class="card-progress__word">{{ t("card.captures.tallyOk", { n: tally.conform }, tally.conform) }}</span></span> · <span data-mark="adjust" :data-n="tally.adjust"><span class="card-progress__word">{{ t("card.captures.tallyAdjust", { n: tally.adjust }) }}</span></span> · <span data-mark="none" :data-n="tally.none"><span class="card-progress__word">{{ t("card.captures.tallyNone", { n: tally.none }) }}</span></span><template v-if="tally.pending"> · <span class="card-progress__wait" data-mark="wait" :data-n="tally.pending"><span class="card-progress__word">{{ t("card.captures.tallyWait", { n: tally.pending }) }}</span></span></template>
    </span>
    <span v-if="sheet || !seen" class="card-progress__finish"><slot name="finish" /></span>
  </nav>
</template>
