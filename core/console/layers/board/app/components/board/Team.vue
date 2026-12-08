<script setup lang="ts">
// « Équipe du board »: every agent of the board's team, the Steward (crowned) first, drawn in the popover behind the header's « +N ». A line each:
// its face, name and posts (or its department when it holds none), its state under them (au travail, silencieux: none while the board cannot say;
// `awaits`: a mark `--sk-human` while a conversation of the board waits for the Director); to the right, « Sa page », its id to copy, the number of its
// cards in progress (a button: it filters the board's cards to that agent's, pressed while it does; the reliefs in its tip) and a « ⋯ » menu where
// « Renvoyer du board » is confirmed, greyed with its reason for a holder; a click on the line opens the conversation. Then « Recruter » (an agent
// that holds no post of the board: one click recruits). After an edit, one line says where it was written (`written`), and `warned` that a first
// recruitment bounded the team. Presenter: it emits whom to talk to, and what the recruiting asks.
import type { BoardPresence, BoardRecruit, BoardRecruitable } from "../../utils/boardTeam";

const props = defineProps<{
  recruits: BoardRecruit[]; head?: string; atWork: readonly string[] | null; agent?: string;
  adding?: boolean; options?: BoardRecruitable[]; added?: string; busy?: boolean; failure?: string; written?: string; warned?: boolean;
}>();
const emit = defineEmits<{ open: [agent: string]; toggle: []; filter: [agent: string]; recruit: [agent: BoardRecruitable]; dismiss: [agent: string]; copy: [id: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const team = computed(() => [...props.recruits.filter((r) => r.agent === props.head), ...props.recruits.filter((r) => r.agent !== props.head)]);
const presence = (r: BoardRecruit): BoardPresence | undefined => boardPresence(props.atWork, r.agent);
const menu = ref("");   // the recruit whose « ⋯ » menu is open
const sure = ref("");   // the recruit whose dismissal waits for its confirmation
const toggleMenu = (agent: string) => { menu.value = menu.value === agent ? "" : agent; sure.value = ""; };
const dismiss = (agent: string) => {
  if (sure.value !== agent) { sure.value = agent; return; }
  menu.value = ""; sure.value = "";
  emit("dismiss", agent);
};
</script>

<template>
  <section class="board-team" :aria-label="t('board.team.label')" data-test="board-team">
    <header class="board-team__head">
      <b>{{ t('board.team.label') }}</b>
      <button type="button" class="board-recruits__add" :aria-expanded="!!adding" :aria-label="t('board.team.recruit')" :title="t('board.team.recruit')" data-test="board-recruit-add" @click="$emit('toggle')">
        <UIcon name="i-lucide-plus" class="icon-s" /><span>{{ t('board.team.recruitShort') }}</span>
      </button>
    </header>
    <div v-if="adding" class="board-recruits__pick" data-test="board-recruit-pick">
      <p class="board-recruits__ask">{{ t('board.team.available') }}</p>
      <button v-for="o in options" :key="o.agent" type="button" class="board-recruits__option" :disabled="busy" data-test="board-recruit-option" @click="$emit('recruit', o)">
        <BasePersonaFace :persona="{ id: o.agent, name: o.agent_name, has_face: o.has_face }" />
        <span class="board-recruit__text">
          <span class="board-recruit__name">{{ o.agent_name }}</span>
          <BaseRole :title="o.title" :description="o.description" />
        </span>
      </button>
      <p v-if="!options?.length" class="board-recruits__none" data-test="board-recruit-none">{{ t('board.team.none') }}</p>
    </div>
    <BaseNotice v-if="failure" tone="bad" data-test="board-recruit-failure">{{ failure }}</BaseNotice>
    <BaseNotice v-if="warned" tone="warn" data-test="board-recruit-bound">{{ t('board.team.bound') }}</BaseNotice>
    <p v-if="!team.length" class="board-recruits__none" data-test="board-recruits-empty">{{ t('board.team.empty') }}</p>
    <ul v-else class="board-recruits" data-test="board-recruits">
      <li v-for="r in team" :key="r.agent" class="board-recruit" :data-new="r.agent === added || undefined" :data-presence="presence(r)" :data-awaits="r.awaits || undefined" data-test="board-recruit">
        <button type="button" class="board-recruit__talk" :aria-label="boardRecruitText(r, presence(r), tongue)" data-test="board-recruit-talk" @click="$emit('open', r.agent)">
          <span class="board-recruit__face">
            <BasePersonaFace :persona="{ id: r.agent, name: r.agent_name, has_face: r.has_face }" />
            <UIcon v-if="r.agent === head" name="i-lucide-crown" class="icon-s board-recruit__crown" data-head />
          </span>
          <span class="board-recruit__text">
            <span class="board-recruit__name">{{ r.agent_name }}</span>
            <BaseRole :title="r.title" :description="r.description" />
            <small class="board-recruit__posts">{{ boardRecruitSub(r) }}</small>
            <small v-if="presence(r)" class="board-recruit__state" data-test="board-recruit-state">{{ boardPresenceText(presence(r), tongue) }}</small>
          </span>
        </button>
        <span class="board-recruit__side">
          <button v-if="r.cards" type="button" class="board-recruit__count num" :aria-pressed="agent === r.agent" :aria-label="boardRecruitFilterText(r, tongue)" :title="boardRecruitTip(r, tongue)" data-test="board-recruit-missions" @click="$emit('filter', r.agent)">{{ r.cards }}</button>
          <NuxtLink :to="agentPath(r.agent)" class="board-recruit__page" :aria-label="t('board.team.seePage', { name: r.agent_name })" data-test="board-recruit-page">{{ t('board.team.page') }}</NuxtLink>
          <BaseCopyId :id="r.agent" class="board-recruit__id" @copy="(id) => $emit('copy', id)" />
          <span class="board-recruit__more">
            <button type="button" class="board-recruits__add" :aria-expanded="menu === r.agent" :aria-label="t('board.team.actions', { name: r.agent_name })" aria-haspopup="menu" data-test="board-recruit-actions" @click="toggleMenu(r.agent)">
              <UIcon name="i-lucide-ellipsis" class="icon-s" />
            </button>
            <div v-if="menu === r.agent" class="board-recruit__menu" role="menu" data-test="board-recruit-menu">
              <button type="button" role="menuitem" :disabled="!!boardRecruitKept(r, tongue) || busy" :title="boardRecruitKept(r, tongue) || undefined" data-danger data-test="board-recruit-dismiss" @click="dismiss(r.agent)">{{ sure === r.agent ? t('board.team.confirmDismiss') : t('board.team.dismiss') }}</button>
              <small v-if="boardRecruitKept(r, tongue)" class="board-recruits__none" data-test="board-recruit-kept">{{ boardRecruitKept(r, tongue) }}</small>
            </div>
          </span>
        </span>
      </li>
    </ul>
    <p v-if="written" class="board-recruits__written" data-test="board-recruit-written"><i18n-t keypath="board.team.written" tag="span"><template #file><code>{{ written }}</code></template></i18n-t></p>
  </section>
</template>
