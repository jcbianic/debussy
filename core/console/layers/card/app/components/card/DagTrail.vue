<script setup lang="ts">
// A box open: the DAG shrunk to a trail that stays under the header. « ← DAG » and the miniature (which unfolds it again), what the box
// comes after (« Après », two chips and « +n »), the box, what it unblocks (« Débloque », the same), and, when others wait, the ready
// box before and the one after. On a narrow screen the miniature gives way to the strip of marks (`CardDagFrise`) and the path to one line (the level, what it comes after, what it unblocks). It keeps nothing: the box open is the page's (`v-model:box` of CardDag).
import type { CardDagBoxView } from "../../utils/dag";

const { t } = useI18n();
const tongue = useTongue();
const SHOWN = 2;
const props = defineProps<{ boxes: readonly CardDagBoxView[]; current: string; before?: string; after?: string; labels?: Readonly<Record<string, string>> }>();
const emit = defineEmits<{ open: [id: string]; back: [] }>();
const box = computed(() => props.boxes.find((b) => b.id === props.current));
const named = (ids: readonly string[]) => ids.map((id) => props.boxes.find((b) => b.id === id)).filter((b): b is CardDagBoxView => !!b);
const needs = computed(() => named(box.value?.needs ?? []));
const unblocks = computed(() => named(box.value?.unblocks ?? []));
const levels = computed(() => Math.max(0, ...props.boxes.map((b) => b.level)) + 1);
const nameOf = (id: string) => props.labels?.[id] ?? props.boxes.find((b) => b.id === id)?.label ?? id;
const line = computed(() => (box.value ? cardDagLevelLine(box.value, props.boxes, tongue.value) : ""));
const answered = computed(() => box.value?.bar.filter(Boolean).length ?? 0);
</script>

<template>
  <nav v-if="box" class="card-dag__trail" :aria-label="t('card.dag.where')" data-test="card-dag-trail">
    <UButton size="sm" color="neutral" variant="outline" :label="t('card.dag.back')" :title="t('card.dag.backHint')" data-test="card-dag-back" @click="emit('back')" />
    <button type="button" class="card-dag__mini" :aria-label="t('card.dag.unfold')" :title="t('card.dag.unfoldHint', { n: box.level + 1, total: levels })" data-test="card-dag-mini" @click="emit('back')">
      <CardDagMap :boxes="boxes" mini :current="current" />
    </button>
    <CardDagFrise :boxes="boxes" :current="current" />
    <p class="card-dag__level-line" data-test="card-dag-level-line">{{ line }}</p>
    <div class="card-dag__path">
      <span class="card-dag__lbl">{{ t("card.dag.after") }}</span>
      <span class="card-dag__chips" data-test="card-dag-needs">
        <button v-for="b in needs.slice(0, SHOWN)" :key="b.id" type="button" class="card-dag__chip" :data-state="b.state" :title="`${b.label} · ${tongue.label(CARD_DAG_STATES[b.state]!)}`" @click="emit('open', b.id)">{{ b.label }}</button>
        <span v-if="needs.length > SHOWN" class="card-dag__more" data-test="card-dag-needs-more">+{{ needs.length - SHOWN }}</span>
        <span v-if="!needs.length" class="card-dag__none">{{ t("card.dag.noneFirst") }}</span>
      </span>
      <span class="card-dag__lbl" aria-hidden="true">›</span>
      <span class="card-dag__current" aria-current="location" data-test="card-dag-current">{{ box.label }}<small v-if="box.bar.length">{{ answered }}/{{ box.bar.length }}</small></span>
      <span class="card-dag__lbl" aria-hidden="true">›</span>
      <span class="card-dag__lbl">{{ t("card.dag.unblocks") }}</span>
      <span class="card-dag__chips" data-test="card-dag-unblocks">
        <button v-for="b in unblocks.slice(0, SHOWN)" :key="b.id" type="button" class="card-dag__chip" :data-state="b.state" :title="`${b.label} · ${tongue.label(CARD_DAG_STATES[b.state]!)}`" @click="emit('open', b.id)">{{ b.label }}</button>
        <span v-if="unblocks.length > SHOWN" class="card-dag__more" data-test="card-dag-unblocks-more">+{{ unblocks.length - SHOWN }}</span>
        <span v-if="!unblocks.length" class="card-dag__none">{{ t("card.dag.noneLast") }}</span>
      </span>
    </div>
    <div v-if="before || after" class="card-dag__others" :aria-label="t('card.dag.others')">
      <UButton v-if="before" size="sm" color="neutral" variant="outline" :label="`‹ ${nameOf(before)}`" :title="t('card.dag.previousReady')" data-test="card-dag-previous" @click="emit('open', before)" />
      <UButton v-if="after && after !== before" size="sm" color="neutral" variant="outline" :label="`${nameOf(after)} ›`" :title="t('card.dag.nextReady')" data-test="card-dag-next" @click="emit('open', after)" />
    </div>
  </nav>
</template>
