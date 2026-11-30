<script setup lang="ts">
// The recruits that follow the steward in a board's page header, after its pill: five round faces, each with its state, then « +N » that opens the whole
// team (the `team` slot, drawn in the popover; `open` is its state, which the page also opens by a key). Compact or narrow, CSS keeps « +N » alone: its
// count is then how many of the whole team (`all`) are at work (`working`: none while the board cannot say, then the team's size). Each face's peek is told the work read for the agent peeked at (`work`). Presenter: it emits whom to talk to and whom is peeked at.
import type { BoardAgentWork, BoardRecruit } from "../../utils/boardTeam";

const open = defineModel<boolean>("open", { default: false });
const props = defineProps<{ shown: BoardRecruit[]; more: number; all: number; working: number | null; atWork: readonly string[] | null; awaiting?: boolean; work?: BoardAgentWork | null; held?: boolean }>();
defineEmits<{ open: [agent: string]; peek: [agent: string]; talk: [agent: string] }>();
const { t } = useI18n();
const count = computed(() => (props.working === null ? `${props.all}` : `${props.working}/${props.all}`));
const says = computed(() => (props.working === null ? t("board.recruitPills.all", { n: props.all }) : t("board.recruitPills.working", { n: props.working, all: props.all })));
const rest = computed(() => t("board.recruitPills.rest", { n: props.more }));
</script>

<template>
  <span v-if="all" class="recruit-pills" role="group" :aria-label="t('board.team.label')" data-test="board-recruit-pills">
    <BoardRecruitPill v-for="r in shown" :key="r.agent" :recruit="r" :presence="boardPresence(atWork, r.agent)" :work="work" :held="held" @open="$emit('open', $event)" @peek="$emit('peek', $event)" @talk="$emit('talk', $event)" />
    <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
      <button type="button" class="recruit-more num" :title="says" :aria-label="more ? t('board.recruitPills.openRest', { rest }) : t('board.recruitPills.openAll')" aria-keyshortcuts="e" :data-awaits="awaiting || undefined" data-test="board-recruit-more">
        <span class="recruit-more__rest">{{ more ? `+${more}` : "···" }}</span><span class="recruit-more__all">{{ count }}</span>
      </button>
      <template #content><slot name="team" /></template>
    </UPopover>
  </span>
</template>
