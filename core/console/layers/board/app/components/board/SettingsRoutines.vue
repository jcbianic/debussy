<script setup lang="ts">
// The section Routines: each routine the file declares, the cards the board opens by itself: its interval, its type, its title and brief, its conditions (the account's quota, the places
// left, an empty board), each as the view says it with the line it is written on; then the switch of this machine, read only (« se coupe sur la page du board »), and what holds the routine back
// as the brick says it (`held`, `why`). Presenter: the routines' acts are the board's page's.
import type { BoardView } from "../../utils/boards";
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ board: Pick<BoardView, "id" | "routines">; routines: readonly BoardRoutine[]; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const stateOf = (id: string) => props.routines.find((r) => r.routine.id === id);
const line = (i: number, key = "") => boardLine(props.places, `routines[${i}]${key}`);
</script>

<template>
  <ul class="board-settings__entries">
    <li v-for="(r, i) in board.routines" :key="r.id" class="board-settings__entry" :data-test="`board-settings-routine-${r.id}`">
      <h4 class="board-settings__sub" data-key="routines.label">{{ r.label }} <small class="num" data-key="routines.id">{{ r.id }}</small></h4>
      <dl class="board-settings__rows">
        <BoardSetting data-key="routines.every" :label="t('board.settings.routines.every')" :value="boardEveryText(r.every, tongue)" source="file" :line="line(i, '.every')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="routines.type" :label="t('board.settings.routines.type')" :value="r.type || t('board.settings.routines.firstType')" source="file" :line="line(i, '.type')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="routines.title" :label="t('board.settings.routines.title')" :value="r.title" source="file" :line="line(i, '.title')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="routines.brief" :label="t('board.settings.routines.brief')" :value="r.brief || t('board.settings.identity.none')" source="file" :line="line(i, '.brief')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="routines.when.quota" :label="t('board.settings.routines.quota')" :value="r.quota || '—'" source="file" :line="line(i, '.when.quota')" :linked="linked" :fallback="t('board.settings.routines.noCondition')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="routines.when.places" :label="t('board.settings.routines.places')" :value="r.places ? String(r.places) : '—'" source="file" :line="line(i, '.when.places')" :linked="linked" :fallback="t('board.settings.routines.noCondition')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="routines.when.empty" :label="t('board.settings.routines.empty')" :value="r.empty ? t('board.settings.routines.emptyAsked') : '—'" source="file" :line="line(i, '.when.empty')" :linked="linked" :fallback="t('board.settings.routines.noCondition')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting
          v-if="stateOf(r.id)" data-test="board-routine-switch" :label="t('board.settings.routines.switch')" :value="stateOf(r.id)!.on ? t('board.settings.routines.on') : t('board.settings.routines.off')"
          source="machine" :to="boardPath(board.id)" :action="t('board.settings.routines.setOnBoard')"
        />
      </dl>
      <BasePill v-if="stateOf(r.id)?.held" :tone="boardRoutineTone(stateOf(r.id)!.held)" data-test="board-routine-held">{{ boardRoutineHeld(stateOf(r.id)!.held, tongue) }} : {{ stateOf(r.id)!.why }}</BasePill>
    </li>
  </ul>
</template>
