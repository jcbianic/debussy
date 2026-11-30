<script setup lang="ts">
// A family's tile in the grid of the page: its icon, its label, its count and its pastille, which says the status in full (a colour alone says nothing). A link to its section. Presenter.
import type { BoardFamily } from "../../utils/boardSettings";

const props = defineProps<{ family: BoardFamily }>();
defineEmits<{ goto: [id: string] }>();
const { t } = useI18n();
const label = useLabel();
const def = computed(() => BOARD_FAMILIES.find((f) => f.id === props.family.id)!);
const status = computed(() => label(BOARD_STATUS_LABEL[props.family.status]));
</script>

<template>
  <a :href="`#board-settings-${family.id}`" class="board-tile" :data-status="family.status" :data-test="`board-tile-${family.id}`" :aria-label="t('board.settings.tile.label', { family: label(def.label), status, count: family.count })" @click.prevent="$emit('goto', family.id)">
    <UIcon :name="def.icon" class="icon-m" aria-hidden="true" />
    <span class="board-tile__label">{{ label(def.label) }}</span>
    <b class="board-tile__count num">{{ family.count }}</b>
    <span v-if="family.status !== 'unchecked'" class="board-tile__dot" role="img" :aria-label="status" :title="status" data-test="board-tile-status" />
  </a>
</template>
