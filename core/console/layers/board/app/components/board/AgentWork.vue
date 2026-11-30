<script setup lang="ts">
// « En cours » of a recruit's panel (card 171): what the agent does on this board, a line per session in the order the brick gives (what works first, then the
// most recent: the console sorts nothing). Each line: a dot (at work or silent), its card's number, title and state, or its post's label, or « Conversation », the
// mark « par délégation », « à vous » when a conversation waits for the Director, since when, and its last sentence (two lines, cut by CSS). A click on the line leads to
// its session, the card's number to the card. With none, it says so and offers the conversation; « N autres ailleurs » leads to the agent's page.
// `work` is what the brick says, null while it is not read. Presenter: it emits that the Director wants to write.
import type { BoardAgentWork, BoardPresence, BoardRecruit } from "../../utils/boardTeam";

const props = defineProps<{ recruit: BoardRecruit; presence?: BoardPresence; work: BoardAgentWork | null; board: string; now: number; cardTo: (card: { board: string; id: number }) => string; sessionTo: (session: string) => string }>();
defineEmits<{ talk: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { duration } = useFormat();
const persona = computed(() => ({ id: props.recruit.agent, name: props.recruit.agent_name, has_face: props.recruit.has_face }));
</script>

<template>
  <div class="agent-work" data-test="agent-work">
    <div class="agent-work__who">
      <BasePersonaFace :persona="persona" />
      <span class="agent-work__text">
        <b class="agent-work__name">{{ recruit.agent_name }}</b>
        <BaseRole :title="recruit.title" :description="recruit.description" />
        <small class="agent-work__posts">{{ boardRecruitSub(recruit) }}</small>
      </span>
      <small v-if="presence" class="agent-work__state" :data-presence="presence">{{ boardPresenceText(presence, tongue) }}</small>
      <NuxtLink :to="agentPath(recruit.agent)" class="agent-peek__act" data-test="work-page">{{ t('board.agentWork.page') }}</NuxtLink>
    </div>
    <template v-if="work">
      <ul v-if="work.sessions.length" class="agent-work__lines">
        <li v-for="s in work.sessions" :key="s.session" class="agent-work__line" :data-working="s.working || undefined" data-test="work-line">
          <span class="agent-work__dot" :title="s.working ? t('board.agentWork.working') : t('board.agentWork.silent')" />
          <NuxtLink :to="sessionTo(s.session)" class="agent-work__main" data-test="work-session">
            <span class="agent-work__what" data-test="work-what">{{ s.kind === "talk" ? t('board.agentWork.talk') : s.what }}</span>
            <small v-if="s.state_label" class="agent-work__label">{{ s.state_label }}</small>
            <small v-if="s.delegated" class="agent-work__mark" data-test="work-delegated">{{ t('board.agentWork.delegated') }}</small>
            <small v-if="s.awaits" class="agent-work__mark agent-work__mark--you" data-test="work-awaits">{{ t('board.agentWork.awaits') }}</small>
            <small v-if="s.since" class="agent-work__since">{{ t('board.agentWork.since', { for: duration(s.since, null, now) }) }}</small>
            <span v-if="s.said" class="agent-work__said" data-test="work-said">{{ s.said }}</span>
          </NuxtLink>
          <NuxtLink v-if="s.card" :to="cardTo({ board, id: s.card })" class="agent-work__n num" :aria-label="t('board.agentWork.card', { n: s.card })" data-test="work-card">#{{ s.card }}</NuxtLink>
        </li>
      </ul>
      <div v-else class="agent-work__empty" data-test="work-empty">
        <BaseEmpty>{{ t('board.agentWork.empty') }}</BaseEmpty>
        <button type="button" class="agent-peek__act" data-test="work-write" @click="$emit('talk')">{{ t('board.agentWork.write') }}</button>
      </div>
      <NuxtLink v-if="work.elsewhere > 0" :to="agentPath(recruit.agent)" class="agent-work__elsewhere" data-test="work-elsewhere">{{ t('board.agentWork.elsewhere', { n: work.elsewhere }, work.elsewhere) }}</NuxtLink>
    </template>
  </div>
</template>
