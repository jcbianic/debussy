<script setup lang="ts">
// What the board's team shows of its agents, in the popover behind the header's « +N » and in the rail's fold alike (Team, TeamFold): the choice of an agent
// to recruit when it is open, then a line each, the Steward (crowned) first: its face, name and posts, its state under them (au travail, silencieux: none while
// the board cannot say); to the right, « Sa page », its id to copy; beside its name, a mark while a relief of it lives and the number of its live assignments;
// a click on the line opens the conversation. The recruiting asks the agents available, then the post when it fits several. Presenter: it emits whom to talk to, and what the recruiting asks.
import type { BoardPresence, BoardRecruit, BoardRecruitable } from "../../utils/boards";

const props = defineProps<{
  recruits: BoardRecruit[]; head?: string; atWork: readonly string[] | null;
  adding?: boolean; options?: BoardRecruitable[]; step?: BoardRecruitable | null; added?: string; busy?: boolean; failure?: string;
}>();
defineEmits<{ open: [agent: string]; choose: [agent: BoardRecruitable]; back: []; recruit: [agent: BoardRecruitable, post: string]; copy: [id: string] }>();
const team = computed(() => [...props.recruits.filter((r) => r.agent === props.head), ...props.recruits.filter((r) => r.agent !== props.head)]);
const presence = (r: BoardRecruit): BoardPresence | undefined => boardPresence(props.atWork, r.agent);
</script>

<template>
  <div class="board-team__list">
    <div v-if="adding" class="board-recruits__pick" data-test="board-recruit-pick">
    <BaseNotice v-if="failure" tone="bad" data-test="board-recruit-failure">{{ failure }}</BaseNotice>
    <template v-if="step">
      <button type="button" class="board-recruits__back" data-test="board-recruit-back" @click="$emit('back')">← Agents</button>
      <p class="board-recruits__ask">Quel poste pour {{ step.agent_name }} ?</p>
      <button v-for="p in step.posts" :key="p" type="button" class="board-recruits__option" :disabled="busy" data-test="board-recruit-post" @click="$emit('recruit', step, p)">
        <span class="board-recruit__name">{{ p }}</span>
      </button>
    </template>
    <template v-else>
      <p class="board-recruits__ask">Agents disponibles</p>
      <button v-for="o in options" :key="o.agent" type="button" class="board-recruits__option" :disabled="busy" data-test="board-recruit-option" @click="$emit('choose', o)">
        <BasePersonaFace :persona="{ id: o.agent, name: o.agent_name, has_face: o.has_face }" />
        <span class="board-recruit__text">
          <span class="board-recruit__name">{{ o.agent_name }} <code class="mono board-recruit__id" data-test="board-recruit-option-id">{{ o.agent }}</code></span>
          <small class="board-recruit__posts">{{ o.posts.join(" · ") }}</small>
        </span>
      </button>
      <p v-if="!options?.length" class="board-recruits__none" data-test="board-recruit-none">Aucun agent à recruter : ils tiennent tous un poste, ou aucun poste ne convient à leur fonction.</p>
    </template>
  </div>
  <ul class="board-recruits" data-test="board-recruits">
    <li v-for="r in team" :key="r.agent" class="board-recruit" :data-duty="r.on_duty || undefined" :data-new="r.agent === added || undefined" :data-presence="presence(r)" data-test="board-recruit">
      <button type="button" class="board-recruit__talk" :aria-label="boardRecruitText(r, presence(r))" data-test="board-recruit-talk" @click="$emit('open', r.agent)">
        <span class="board-recruit__face">
          <BasePersonaFace :persona="{ id: r.agent, name: r.agent_name, has_face: r.has_face }" />
          <UIcon v-if="r.agent === head" name="i-lucide-crown" class="icon-s board-recruit__crown" data-head />
        </span>
        <span class="board-recruit__text">
          <span class="board-recruit__name">{{ r.agent_name }}
            <BasePill v-if="r.on_duty" tone="ok" data-test="board-recruit-duty">en service</BasePill>
            <span v-if="r.assignments" class="board-recruit__count num" :title="`${r.assignments} affectation${r.assignments > 1 ? 's' : ''} en cours`" data-test="board-recruit-assignments">{{ r.assignments }}</span>
          </span>
          <small class="board-recruit__posts">{{ r.posts.join(", ") }}</small>
          <small v-if="presence(r)" class="board-recruit__state" data-test="board-recruit-state">{{ boardPresenceText(presence(r)) }}</small>
        </span>
      </button>
      <span class="board-recruit__side">
      <NuxtLink :to="agentPath(r.agent)" class="board-recruit__page" :aria-label="`Voir ${r.agent_name} : sa page`" data-test="board-recruit-page">Sa page</NuxtLink>
      <BaseCopyId :id="r.agent" class="board-recruit__id" @copy="(id) => $emit('copy', id)" />
      </span>
    </li>
  </ul>
  </div>
</template>
