<script setup lang="ts">
// A routine's conditions, all together, whatever holds it (card 670): the live cards against the instance's bound, the free places, the quota, and, for a routine that arms, the issues it may still take
// (`issues`, null: it arms nothing; `left` null: not read, `failure` says why). The one that holds is marked.
// The issues hold nothing back (the engine opens the card whatever is left): their line is marked neither way when none is left or they are not read. Under the live cards, how many of them wait for the reader (`waiting`, emitted as a way there);
// under the list, what it may still arm before the bound, at the mean cost of a card (`mean`). Presenter: the checks are the brick's, only drawn.
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ checks: BoardRoutine["checks"]; quota: string; waiting: number; mean: number | null; issues: { left: number | null; label: string; failure: string } | null }>();
defineEmits<{ waiting: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const icons = { live: "i-lucide-layers", places: "i-lucide-armchair", quota: "i-lucide-gauge", left: "i-lucide-milestone" };
type Row = { id: keyof typeof icons; label: string; held: boolean; value: string; note: string; unmarked?: boolean };
const rows = computed<Row[]>(() => [
  ...props.checks.map((c): Row => {
    if (c.id === "live") return { id: c.id, label: t("board.routines.conditions.live"), held: c.held, value: `${c.have ?? "—"} / ${c.need ?? "—"}`, note: "" };
    if (c.id === "places") return { id: c.id, label: t("board.routines.conditions.places"), held: c.held, value: String(c.have ?? "—"), note: c.need === null ? "" : t("board.routines.conditions.needed", { n: c.need }) };
    return { id: c.id, label: t("board.routines.conditions.quota"), held: c.held, value: c.held ? t("board.routines.conditions.over") : t("board.routines.conditions.ok"), note: props.quota ? t("board.routines.asksQuota", { quota: props.quota }) : "" };
  }),
  ...(props.issues ? [{ id: "left" as const, held: false, unmarked: !props.issues.left, label: props.issues.label ? t("board.routines.conditions.issuesOf", { group: props.issues.label }) : t("board.routines.conditions.issues"), value: props.issues.left === null ? "…" : t("board.routines.conditions.left", { n: props.issues.left }), note: "" }] : []),
]);
const reach = computed(() => boardRoutineReach(props.checks.find((c) => c.id === "live"), props.issues?.left ?? null, props.mean));
</script>

<template>
  <section v-if="rows.length" class="routine-conditions" data-test="routine-conditions">
    <p class="stewards-panel__label">{{ t('board.routines.conditions.title') }}</p>
    <ul class="routine-conditions__list">
      <li v-for="r in rows" :key="r.id" class="routine-condition" :data-hold="r.held ? '' : undefined" :data-test="`routine-condition-${r.id}`">
        <UIcon :name="icons[r.id]" class="icon-s" />
        <span class="routine-condition__label">{{ r.label }}<small v-if="r.note"> · {{ r.note }}</small></span>
        <span class="routine-condition__value num">{{ r.value }}</span>
        <template v-if="!r.unmarked">
          <UIcon :name="r.held ? 'i-lucide-pause' : 'i-lucide-check'" class="icon-s routine-condition__mark" aria-hidden="true" />
          <span class="routine-condition__said">{{ r.held ? t('board.routines.conditions.holds') : t('board.routines.conditions.fine') }}</span>
        </template>
        <span v-else class="icon-s" aria-hidden="true" />
        <span v-if="r.id === 'live' && waiting" class="routine-condition__more">
          <button type="button" class="routine-condition__waiting" data-test="routine-waiting" @click="$emit('waiting')">{{ t('board.routines.conditions.waiting', { n: waiting }) }}</button>
        </span>
        <span v-if="r.id === 'left' && issues?.failure" class="routine-condition__more" data-test="routine-issues-error">{{ t('board.routines.conditions.failure') }} {{ issues.failure }}</span>
      </li>
    </ul>
    <p v-if="reach" class="routine-conditions__reach" data-test="routine-reach">
      {{ t('board.routines.conditions.reach') }} <b class="num">{{ t('board.routines.conditions.cards', { n: reach.cards }) }}</b>
      <template v-if="reach.cards"> <b class="num">≈ {{ usd(reach.usd, tongue) }}</b> <span>{{ t('board.routines.conditions.mean', { cost: usd(mean!, tongue) }) }}</span></template>
    </p>
  </section>
</template>
