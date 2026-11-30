<script setup lang="ts">
// A family's section of the page: folded by default (the grid and the dock lead to it, and open it), its head saying the family, its figure, its status in words and the
// table of the grammar it reads. Folded, its body stays in the page, hidden `until-found`: the browser's search finds its text and opens it (`beforematch`). Presenter.
import type { BoardFamily } from "../../utils/boardSettings";

const props = defineProps<{ family: BoardFamily }>();
const open = defineModel<boolean>("open", { default: false });
const { t } = useI18n();
const label = useLabel();
const def = computed(() => BOARD_FAMILIES.find((f) => f.id === props.family.id)!);
const status = computed(() => label(BOARD_STATUS_LABEL[props.family.status]));
const key = computed(() => props.family.tables.join(" · "));
const body = computed(() => `board-fold-${props.family.id}`);
const figure = computed(() => (props.family.figure.value === "—" ? "" : String(props.family.figure.value)));
</script>

<template>
  <section class="board-fold" :data-test="`board-settings-${family.id}`" :data-status="family.status" :data-grammar="family.tables.join(' ')" :data-declared="family.count > 0" :data-open="open || undefined" :id="`board-settings-${family.id}`">
    <h3 class="board-fold__bar">
      <button type="button" class="board-fold__head" :aria-expanded="open" :aria-controls="body" @click="open = !open">
        <UIcon :name="def.icon" class="icon-s board-fold__icon" aria-hidden="true" />
        <span class="board-fold__title">{{ label(def.label) }}</span>
        <b v-if="figure" class="board-fold__figure num" data-test="board-fold-figure">{{ figure }}</b>
        <span class="board-status" :data-status="family.status" data-test="board-fold-status">{{ status }}</span>
        <code class="board-fold__key">{{ key }}</code>
        <UIcon name="i-lucide-chevron-down" class="icon-s board-fold__chevron" aria-hidden="true" />
      </button>
    </h3>
    <div :id="body" class="board-fold__body" :hidden.attr="open ? undefined : 'until-found'" @beforematch="open = true"><slot /></div>
  </section>
</template>
