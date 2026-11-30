<script setup lang="ts">
// The peek: what a hover or a focus on a recruit's face opens (card 171). Its name, role, posts and state; the cards it serves (five at most, then
// « et N autres »), the reliefs of its posts at work (the sessions of kind `post`), « vous attend » while a conversation waits for the Director, and
// two ways on: its page, and « Converser » (the panel). `work` is what the brick says, null while it is not read. Presenter: it emits whom to talk to.
import type { BoardAgentWork, BoardPresence, BoardRecruit } from "../../utils/boardTeam";

const props = defineProps<{ recruit: BoardRecruit; presence?: BoardPresence; work?: BoardAgentWork | null }>();
defineEmits<{ talk: [agent: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const persona = computed(() => ({ id: props.recruit.agent, name: props.recruit.agent_name, has_face: props.recruit.has_face }));
const cards = computed(() => boardPeekCards(props.work?.cards ?? []));
const posts = computed(() => (props.work?.sessions ?? []).filter((s) => s.kind === "post"));
</script>

<template>
  <div :id="`peek-${recruit.agent}`" class="agent-peek" :data-presence="presence" role="tooltip" data-test="peek">
    <div class="agent-peek__who">
      <BasePersonaFace :persona="persona" />
      <span class="agent-peek__text">
        <b class="agent-peek__name">{{ recruit.agent_name }}</b>
        <BaseRole :title="recruit.title" :description="recruit.description" />
        <small class="agent-peek__posts">{{ boardRecruitSub(recruit) }}</small>
      </span>
      <small v-if="presence" class="agent-peek__state" data-test="board-recruit-presence">{{ boardPresenceText(presence, tongue) }}</small>
    </div>
    <p v-if="recruit.awaits" class="agent-peek__awaits" data-test="peek-awaits">{{ t('board.peek.awaits') }}</p>
    <ul v-if="cards.shown.length" class="agent-peek__cards">
      <li v-for="c in cards.shown" :key="c.id" class="agent-peek__card" :data-working="c.working || undefined" data-test="peek-card">
        <span class="agent-peek__n num">#{{ c.id }}</span>
        <span class="agent-peek__title">{{ c.title }}</span>
        <small class="agent-peek__label">{{ c.state_label }}</small>
      </li>
    </ul>
    <p v-if="cards.rest" class="agent-peek__more" data-test="peek-more">{{ t('board.peek.more', { n: cards.rest }, cards.rest) }}</p>
    <ul v-if="posts.length" class="agent-peek__posts-live" :aria-label="t('board.peek.reliefs')">
      <li v-for="s in posts" :key="s.session" data-test="peek-post">{{ s.what }}</li>
    </ul>
    <div class="agent-peek__acts">
      <NuxtLink :to="agentPath(recruit.agent)" class="agent-peek__act" data-test="peek-page">{{ t('board.peek.page') }}</NuxtLink>
      <button type="button" class="agent-peek__act" data-test="peek-talk" @click="$emit('talk', recruit.agent)">{{ t('board.peek.talk') }}</button>
    </div>
  </div>
</template>
