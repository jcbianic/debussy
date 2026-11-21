<script setup lang="ts">
// The team of a board in its rail: its recruits, all of them in the brick's order, the head (the steward's holder, crowned) first,
// each a face (its image, or its initial) with the posts it holds (or its department), a dot while it is at work, a mark `--sk-human` while a conversation of the board waits for the Director (`awaits`) (a session of its cards or reliefs runs here) and the number of its cards in progress, the reliefs in the number's tip (the number is a button: it filters the board's cards to that agent's, pressed while it does); its face leads to its page and « Converser » (BaseTalkButton) beside it to the panel of its conversation on this board
// (the head's is the steward's). Its number is in the gutter. The « + » opens the agents to recruit: one
// click recruits. Each line has a « ⋯ » menu: its page, and « Renvoyer du board », confirmed in the menu, greyed with its reason for a holder.
// After an edit, one line says where it was written (`written`, the brick's path), and `warned` says a first recruitment bounded the team. Presenter: it emits what is asked.
import type { BoardRecruit, BoardRecruitable } from "../../utils/boards";

defineProps<{
  recruits: BoardRecruit[]; head?: string;
  agent?: string; adding?: boolean; options?: BoardRecruitable[]; added?: string; busy?: boolean; failure?: string; written?: string; warned?: boolean;
}>();
const emit = defineEmits<{ open: [agent: string]; toggle: []; filter: [agent: string]; recruit: [agent: BoardRecruitable]; dismiss: [agent: string]; copy: [id: string] }>();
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
  <BaseFold title="Recrues" icon="i-lucide-users" :count="recruits.length">
    <template #actions>
      <button type="button" class="board-recruits__add" :aria-expanded="!!adding" aria-label="Recruter un agent" title="Recruter un agent" data-test="board-recruit-add" @click="$emit('toggle')">
        <UIcon name="i-lucide-plus" class="icon-s" />
      </button>
    </template>
    <div v-if="adding" class="board-recruits__pick" data-test="board-recruit-pick">
      <p class="board-recruits__ask">Recruter dans l'équipe</p>
      <button v-for="o in options" :key="o.agent" type="button" class="board-recruits__option" :disabled="busy" data-test="board-recruit-option" @click="$emit('recruit', o)">
        <BasePersonaFace :persona="{ id: o.agent, name: o.agent_name, has_face: o.has_face }" />
        <span class="board-recruit__text">
          <span class="board-recruit__name">{{ o.agent_name }} <code class="mono board-recruit__id" data-test="board-recruit-option-id">{{ o.agent }}</code></span>
        </span>
      </button>
      <p v-if="!options?.length" class="board-recruits__none" data-test="board-recruit-none">Aucun agent à recruter.</p>
    </div>
    <BaseNotice v-if="failure" tone="bad" data-test="board-recruit-failure">{{ failure }}</BaseNotice>
    <BaseNotice v-if="warned" tone="warn" data-test="board-recruit-bound">L'équipe borne désormais les délégations.</BaseNotice>
    <p v-if="!recruits.length" class="board-recruits__none" data-test="board-recruits-empty">Aucune recrue</p>
    <ul v-else class="board-recruits" data-test="board-recruits">
      <li v-for="r in recruits" :key="r.agent" class="board-recruit" :aria-label="boardRecruitState(r)" role="group" :data-new="r.agent === added || undefined" data-test="board-recruit">
        <NuxtLink :to="agentPath(r.agent)" class="board-recruit__face" :data-working="r.working || undefined" :data-awaits="r.awaits || undefined" :aria-label="boardRecruitText(r)" :title="boardRecruitText(r)" data-test="board-recruit-page">
          <BasePersonaFace :persona="{ id: r.agent, name: r.agent_name, has_face: r.has_face }" />
          <UIcon v-if="r.agent === head" name="i-lucide-crown" class="icon-s board-recruit__crown" data-head />
        </NuxtLink>
        <span class="board-recruit__text">
          <span class="board-recruit__name">{{ r.agent_name }}</span>
          <small class="board-recruit__posts">{{ boardRecruitSub(r) }}</small>
        </span>
        <BaseCopyId :id="r.agent" @copy="(id) => $emit('copy', id)" />
        <BaseTalkButton :name="r.agent_name" @talk="$emit('open', r.agent)" />
        <button v-if="r.missions" type="button" class="board-recruit__count num" :aria-pressed="agent === r.agent" :aria-label="boardRecruitFilterText(r)" :title="boardRecruitTip(r)" data-test="board-recruit-missions" @click="$emit('filter', r.agent)">{{ r.missions }}</button>
        <span class="board-recruit__more">
          <button type="button" class="board-recruits__add" :aria-expanded="menu === r.agent" :aria-label="`Actions de ${r.agent_name}`" aria-haspopup="menu" data-test="board-recruit-more" @click="toggleMenu(r.agent)">
            <UIcon name="i-lucide-ellipsis" class="icon-s" />
          </button>
          <div v-if="menu === r.agent" class="board-recruit__menu" role="menu" data-test="board-recruit-menu">
            <NuxtLink :to="boardRecruitPage(r.agent)" role="menuitem" data-test="board-recruit-menu-page" @click="menu = ''">Voir sa page</NuxtLink>
            <button type="button" role="menuitem" :disabled="!!boardRecruitKept(r) || busy" :title="boardRecruitKept(r) || undefined" data-danger data-test="board-recruit-dismiss" @click="dismiss(r.agent)">{{ sure === r.agent ? "Confirmer le renvoi" : "Renvoyer du board" }}</button>
            <small v-if="boardRecruitKept(r)" class="board-recruits__none" data-test="board-recruit-kept">{{ boardRecruitKept(r) }}</small>
          </div>
        </span>
      </li>
    </ul>
    <p v-if="written" class="board-recruits__written" data-test="board-recruit-written">Écrit dans <code>{{ written }}</code>, pas encore commité.</p>
  </BaseFold>
</template>
