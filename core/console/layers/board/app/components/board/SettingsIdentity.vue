<script setup lang="ts">
// The section Identité: each key of [board] with the value the view gives it (resolved: its default is the view's, not the console's), the line the file
// writes it on or « par défaut », and the instance's group, which is the instance's own. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: BoardView; places: Record<string, number> | null; linked: boolean; team: number }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const line = (key: string) => boardLine(props.places, `board.${key}`);
</script>

<template>
  <dl class="board-settings__rows">
    <BoardSetting data-key="board.name" :label="t('board.settings.identity.name')" :value="board.name" source="file" :line="line('name')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.description" :label="t('board.settings.identity.description')" :value="board.description || t('board.settings.identity.none')" source="file" :line="line('description')" :linked="linked" :fallback="t('board.settings.identity.descriptionDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.icon" :label="t('board.settings.identity.icon')" :value="board.icon" source="file" :line="line('icon')" :linked="linked" :fallback="t('board.settings.identity.iconDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.color" :label="t('board.settings.identity.color')" :value="board.color || t('board.settings.identity.none')" source="file" :line="line('color')" :linked="linked" :fallback="t('board.settings.identity.colorDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.self" :label="t('board.settings.identity.self')" :value="board.is_self ? t('board.settings.identity.yes') : t('board.settings.identity.no')" source="file" :line="line('self')" :linked="linked" :fallback="t('board.settings.identity.selfDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.model" :label="t('board.settings.identity.model')" :value="board.model || t('board.settings.identity.own')" source="file" :line="line('model')" :linked="linked" :fallback="t('board.settings.identity.modelDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.steward" :label="t('board.settings.identity.steward')" :value="board.steward ? board.steward.agent_name : t('board.settings.identity.noSteward')" source="file" :line="line('steward')" :linked="linked" :fallback="t('board.settings.identity.stewardDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="board.recruits" :label="t('board.settings.identity.recruits')" :value="board.bounded ? t('board.settings.identity.bounded', { n: team }) : t('board.settings.identity.unbounded')" source="file" :line="line('recruits')" :linked="linked" :fallback="t('board.settings.identity.recruitsDefault')" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-test="board-setting-group" :label="t('board.settings.identity.group')" :value="board.group || t('board.settings.identity.none')" source="instance" />
  </dl>
</template>
