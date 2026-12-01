<script setup lang="ts">
// What the Board brick says of the state or the link selected in the workflow, in words, and the way to its place in the draft.
// Under them, who steps in on a selected state, level by level: on it, through its type, on the whole board.
// Presenter: the page holds the selection and moves the editor's cursor (`reveal`).
import type { Voice } from "~/utils/persona";
import type { BoardFlow } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow | null; selected: string; type: string; director: Voice }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => (props.flow ? flowFacts(props.flow, props.selected, tongue.value) : null));
const state = computed(() => props.flow?.states.find((x) => x.id === props.selected) ?? null);
const presence = computed(() => (props.flow && state.value ? flowPresence(props.flow, state.value, props.type) : []));
const at = (level: string) => presence.value.filter((p) => p.level === level);
const voice = (agent: string) => flowVoice(props.flow!, agent, props.director);
</script>

<template>
  <div class="board-flow-facts" data-test="board-flow-facts">
    <p v-if="!facts" class="board-none">{{ t('board.flowFacts.none') }}</p>
    <template v-else>
      <h3>{{ facts.title }}</h3>
      <ul><li v-for="l in facts.lines" :key="l">{{ l }}</li></ul>
      <template v-if="state && flow">
        <p class="who-h"><UIcon name="i-lucide-users" class="icon-s" />{{ t('board.flowFacts.who.title') }}</p>
        <ul class="who-list" data-test="board-flow-who">
          <template v-for="p in at('state')" :key="p.agent">
            <li v-if="p.kind === 'director'">
              <span class="dir"><BaseVoiceFace :voice="director" /><span class="dir__g"><UIcon name="i-lucide-gavel" /></span></span>
              <span><b>{{ t('board.flow.who.you') }}</b></span>
              <small>{{ p.verdicts.map((v) => (v.same ? t('board.flowFacts.who.same', { state: v.same }) : `« ${v.label} »`)).join(', ') }}</small>
            </li>
            <li v-else><BaseVoiceFace :voice="voice(p.agent)" class="face" :data-kind="p.kind" /><NuxtLink :to="agentPath(p.agent)">{{ voice(p.agent).name }}</NuxtLink><small>{{ p.kind === 'post' ? t('board.flowFacts.who.post') : t('board.flowFacts.who.recruit') }}</small></li>
          </template>
          <li v-if="!at('state').length" class="who-list__empty">{{ t('board.flowFacts.who.none') }}</li>
          <template v-if="at('type').length">
            <li class="who-list__sep"><UIcon name="i-lucide-route" class="icon-s" />{{ t('board.flowFacts.who.byType') }}</li>
            <li v-for="p in at('type')" :key="p.agent" data-far><BaseVoiceFace :voice="voice(p.agent)" class="face" data-kind="post" /><NuxtLink :to="agentPath(p.agent)">{{ voice(p.agent).name }}</NuxtLink><small>{{ t('board.flowFacts.who.handler', { types: p.types.join(', ') }) }}</small></li>
          </template>
          <li class="who-list__sep"><UIcon name="i-lucide-kanban" class="icon-s" />{{ t('board.flowFacts.who.board') }}</li>
          <li v-for="p in at('board')" :key="p.agent" data-far><BaseVoiceFace :voice="voice(p.agent)" class="face" data-kind="post" /><NuxtLink :to="agentPath(p.agent)">{{ voice(p.agent).name }}</NuxtLink><small>{{ t('board.flowFacts.who.steward') }}</small></li>
        </ul>
      </template>
      <UButton v-if="facts.line" size="sm" color="neutral" variant="outline" icon="i-lucide-text-cursor" :label="t('board.flowFacts.reveal')" data-test="board-flow-reveal" @click="$emit('reveal', facts.line)" />
    </template>
  </div>
</template>
