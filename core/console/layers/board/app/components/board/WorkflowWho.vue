<script setup lang="ts">
// The band above the workflow, who steps in at each of its three levels: on the whole board (the Board Steward, which is the watch's too, the posts it marks), on a state
// (a button per face: the Director, a Stage Steward, a recruit the file names; a number only where it stands on two states or more) and on none (the recruits the team lists that
// hold no post and are named on no state: the warning). A face pressed lights the states it stands on (`light`, the agent's id, `DIRECTOR` for the Director); pressed again, the parent lets it go.
// Presenter: the page holds what is lit.
import type { Voice } from "~/utils/persona";
import type { BoardFlow } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow; lit: string; director: Voice }>();
defineEmits<{ light: [agent: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const band = computed(() => flowBand(props.flow));
const voice = (agent: string) => flowVoice(props.flow, agent, props.director);
const named = (agent: string) => flowNamed(props.flow, agent, props.director, tongue.value);
const role = (kind: string) => (kind === "director" ? t("board.flow.band.roleDirector") : kind === "post" ? t("board.flow.band.rolePost") : t("board.flow.band.roleRecruit"));
</script>

<template>
  <div class="board-who" role="group" :aria-label="t('board.flow.band.label')" data-test="board-who">
    <div class="board-who__group" data-level="board">
      <span class="board-who__label"><UIcon name="i-lucide-kanban" class="icon-s" /><span class="board-who__text">{{ t("board.flow.band.board") }}</span></span>
      <span v-for="b in band.board" :key="b.agent" class="who__agent" :title="t('board.flow.band.posts', { name: named(b.agent) })">
        <BasePersonaFace :voice="voice(b.agent)" class="face" data-kind="post" size="m" />
        <span class="post">
          <span v-if="b.posts.includes('steward')" :title="t('board.flow.band.steward')"><UIcon name="i-lucide-crown" class="icon-s" /></span>
          <span v-if="b.posts.includes('watch') && flow.watch" :title="t('board.flow.band.watch', { n: flow.watch.stalled })"><UIcon name="i-lucide-eye" class="icon-s" />{{ t('board.flow.band.minutes', { n: flow.watch.stalled }) }}</span>
        </span>
      </span>
    </div>
    <div class="board-who__group" data-level="state">
      <span class="board-who__label"><UIcon name="i-lucide-square" class="icon-s" /><span class="board-who__text">{{ t("board.flow.band.state") }}</span></span>
      <span class="board-who__faces">
        <button v-for="f in band.states" :key="f.agent" type="button" class="who__face" :aria-pressed="lit === f.agent" :data-agent="f.agent"
                :title="`${named(f.agent)}, ${role(f.kind)} · ${t('board.flow.band.states', { n: f.n }, f.n)}`" :aria-label="`${named(f.agent)}, ${role(f.kind)}, ${t('board.flow.band.states', { n: f.n }, f.n)} : ${t('board.flow.band.light')}`" @click="$emit('light', f.agent)">
          <span v-if="f.kind === 'director'" class="dir"><BasePersonaFace :voice="voice(f.agent)" size="m" /><span class="dir__g"><UIcon name="i-lucide-gavel" /></span></span>
          <BasePersonaFace v-else :voice="voice(f.agent)" class="face" :data-kind="f.kind" size="m" />
          <span v-if="f.kind === 'post'" class="who__badge"><UIcon name="i-lucide-flag" class="icon-s" /></span>
          <span v-if="f.n > 1" class="who__n num">{{ f.n }}</span>
        </button>
      </span>
    </div>
    <div class="board-who__group" data-level="none" :data-warn="band.unplaced.length ? '' : undefined">
      <span class="board-who__label"><UIcon name="i-lucide-circle-dashed" class="icon-s" /><span class="board-who__text">{{ t("board.flow.band.none") }}</span></span>
      <span v-if="band.unplaced.length" class="board-who__faces">
        <button v-for="a in band.unplaced" :key="a" type="button" class="who__face" :aria-pressed="lit === a" :data-agent="a" :title="`${named(a)}, ${role('recruit')}`" :aria-label="`${named(a)}, ${role('recruit')}`" @click="$emit('light', a)">
          <BasePersonaFace :voice="voice(a)" class="face" data-kind="recruit" size="m" />
        </button>
      </span>
      <span v-else class="who__zero" :title="t('board.flow.band.noneTitle')"><UIcon name="i-lucide-check" class="icon-s" />0</span>
    </div>
  </div>
</template>
