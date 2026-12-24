<script setup lang="ts">
import type { BoardView, ListedBoard, NewBoardCard } from "../../utils/boards";

const props = defineProps<{ boards: ListedBoard[]; read?: BoardView | null; unread?: string; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const board = defineModel<string>("board", { required: true });
const form = defineModel<NewBoardCard>("form", { required: true });
const chosen = computed(() => props.boards.find((b) => b.id === board.value));
const whole = computed(() => (props.read?.id === board.value ? props.read : undefined));   // what its types ask and take comes with the board, a moment after the form is open: no card leaves before it is seen, but of a board that could not be read (`unread`)
const type = computed(() => whole.value?.types.find((ty) => ty.id === form.value.type) ?? whole.value?.types[0]);
const born = computed(() => { const s = chosen.value?.states.find((x) => x.id === chosen.value?.start); return s && s.label !== s.id ? s.label : ""; });   // a state with no label of its own reads as its id, which says nothing
watch(board, () => { const { tuning: _other, ...rest } = form.value; form.value = rest; });
const { t } = useI18n();
/** The button stands above any action bar docked at the window's foot under it (`data-foot-bar`), written straight to its style: a scroll draws nothing again. */
const fab = ref<HTMLElement>();
const lift = () => {
  if (!fab.value) return;
  const bars = [...document.querySelectorAll<HTMLElement>("[data-foot-bar]")].map((bar) => bar.getBoundingClientRect());
  fab.value.style.setProperty("--sk-fab-lift", `${boardFabLift(fab.value.getBoundingClientRect(), bars, window.innerHeight)}px`);
};
// The same before the page lives, or the button would be drawn over the bar's own buttons: a script that comes with the page imports nothing.
onPrehydrate((el) => {
  const own = el.querySelector<HTMLElement>(".card-fab")!, at = own.getBoundingClientRect(), foot = window.innerHeight;
  const bars = [...document.querySelectorAll("[data-foot-bar]")].map((bar) => bar.getBoundingClientRect()).filter((b) => b.top < foot && b.bottom > foot - 88 && b.right > at.left && b.left < at.right);
  own.style.setProperty("--sk-fab-lift", `${Math.round(Math.max(0, ...bars.map((b) => foot - b.top)))}px`);
});
let watching: ResizeObserver | undefined;
onMounted(() => {
  lift();
  window.addEventListener("scroll", lift, { passive: true });
  if (typeof ResizeObserver === "undefined") return;
  watching = new ResizeObserver(lift);   // the page grows when what it reads comes, its bars with it; the window's own size too
  watching.observe(document.body);
  watching.observe(document.documentElement);
});
onBeforeUnmount(() => { window.removeEventListener("scroll", lift); watching?.disconnect(); });
defineEmits<{ submit: [] }>();
</script>

<template>
  <div v-if="boards.length">
    <UTooltip :text="t('board.fab.new')" :content="{ side: 'left' }">
      <button ref="fab" type="button" class="card-fab" :aria-label="t('board.fab.new')" data-test="card-fab" @click="open = true"><UIcon name="i-lucide-plus" /></button>
    </UTooltip>
    <BoardNewCard v-model:open="open" v-model:form="form" :types="whole?.types ?? chosen?.types ?? []" :states="whole?.states ?? []" :born="born" :busy="busy" :error="error || (unread ?? '')" :ready="!!whole || (!!chosen && !!unread)" trigger="" @submit="$emit('submit')">
      <template #top>
        <p class="field-hint" data-test="card-fab-when">{{ t('board.fab.when') }}</p>
        <UFormField :label="t('board.fab.board')">
          <BaseSegmented v-model="board" :options="boards.map((b) => ({ id: b.id, label: b.name }))" :label="t('board.fab.board')" class="card-fab__boards" data-test="card-fab-boards" />
        </UFormField>
        <p v-if="!chosen" class="field-hint" data-test="card-fab-choose">{{ t('board.fab.choose') }}</p>
      </template>
      <template #last>
        <BoardTuningRegion v-if="type?.handler?.tunable" :tuning="form.tuning" :board="board" :type="type.id" @update:tuning="(v) => (form = { ...form, tuning: v })" />
      </template>
    </BoardNewCard>
  </div>
</template>
