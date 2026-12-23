<script setup lang="ts">
import type { BoardFamily, BoardSay } from "../../utils/boardSettings";

const props = defineProps<{ family: BoardFamily }>();
defineEmits<{ goto: [id: string] }>();
const { t } = useI18n();
const label = useLabel();
const def = computed(() => BOARD_FAMILIES.find((f) => f.id === props.family.id)!);
const status = computed(() => label(BOARD_STATUS_LABEL[props.family.status]));
const say = (s: BoardSay) => label(s.key, { ...(s.n === undefined ? {} : { n: s.n }), ...s.params }, s.n ?? 1);
const unit = computed(() => (props.family.figure.unit ? say(props.family.figure.unit) : ""));
const figure = computed(() => [props.family.figure.value, unit.value].filter((x) => x !== "").join(" "));
const facts = computed(() => props.family.facts.filter((f) => !f.icon).map(say).join(" · "));
const reasons = computed(() => boardReasons(props.family).map(say).join(" · "));
const named = computed(() => { const family = label(def.value.label); return figure.value ? t("board.settings.tile.label", { family, figure: figure.value, status: status.value }) : t("board.settings.tile.bare", { family, status: status.value }); });
const marks = computed(() => props.family.facts.filter((f) => f.icon).map((f) => ({ icon: f.icon!, n: f.n, text: say(f) })));
</script>

<template>
  <a :href="`#board-settings-${family.id}`" class="board-tile" :data-status="family.status" :data-test="`board-tile-${family.id}`" :aria-label="named" @click.prevent="$emit('goto', family.id)">
    <UIcon :name="def.icon" class="icon-m" aria-hidden="true" />
    <span class="board-tile__label">{{ label(def.label) }}</span>
    <span v-if="family.status !== 'unchecked'" class="board-tile__dot" role="img" :aria-label="status" :title="status" data-test="board-tile-status" />
    <span v-if="figure || family.faces?.length" class="board-tile__figure" data-test="board-tile-figure"><b class="num">{{ family.figure.value }}</b>{{ " " }}<small v-if="unit">{{ unit }}</small>
      <span v-if="family.faces?.length" class="board-tile__faces" aria-hidden="true" data-test="board-tile-faces"><BasePersonaFace v-for="f in family.faces" :key="f.id" :persona="f" size="xs" /></span>
    </span>
    <span v-if="marks.length" class="board-tile__marks"><span v-for="m in marks" :key="m.icon" class="board-tile__mark" :title="m.text" data-test="board-tile-mark"><UIcon :name="m.icon" class="icon-s" aria-hidden="true" />{{ m.n }}</span></span>
    <span v-if="facts" class="board-tile__facts" data-test="board-tile-facts">{{ facts }}</span>
    <span v-if="reasons" class="board-tile__reason" data-test="board-tile-reason">{{ reasons }}</span>
  </a>
</template>
