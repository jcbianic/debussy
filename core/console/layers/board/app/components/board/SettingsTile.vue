<script setup lang="ts">
// A family's tile in the grid of the page, in three lines: its icon, its label and its status (said in full: a colour alone says nothing); its figure with its unit; its short
// facts. A link to its section. Presenter: the model says the figure and the facts, in keys; the tongue writes them.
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
const marks = computed(() => props.family.facts.filter((f) => f.icon).map((f) => ({ icon: f.icon!, n: f.n, text: say(f) })));
</script>

<template>
  <a :href="`#board-settings-${family.id}`" class="board-tile" :data-status="family.status" :data-test="`board-tile-${family.id}`" :aria-label="t('board.settings.tile.label', { family: label(def.label), figure, status })" @click.prevent="$emit('goto', family.id)">
    <UIcon :name="def.icon" class="icon-m" aria-hidden="true" />
    <span class="board-tile__label">{{ label(def.label) }}</span>
    <span v-if="family.status !== 'unchecked'" class="board-tile__dot" role="img" :aria-label="status" :title="status" data-test="board-tile-status" />
    <span class="board-tile__figure" data-test="board-tile-figure"><b class="num">{{ family.figure.value }}</b>{{ " " }}<small v-if="unit">{{ unit }}</small>
      <span v-if="family.faces?.length" class="board-tile__faces" aria-hidden="true" data-test="board-tile-faces"><BasePersonaFace v-for="f in family.faces" :key="f.id" :persona="f" size="xs" /></span>
    </span>
    <span v-if="marks.length" class="board-tile__marks"><span v-for="m in marks" :key="m.icon" class="board-tile__mark" :title="m.text" data-test="board-tile-mark"><UIcon :name="m.icon" class="icon-s" aria-hidden="true" />{{ m.n }}</span></span>
    <span v-if="facts" class="board-tile__facts" data-test="board-tile-facts">{{ facts }}</span>
  </a>
</template>
