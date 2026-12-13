<script setup lang="ts">
// A recruit in the header: a round face with a dot that says its state (au travail, silencieux: none while the board cannot say), and a mark of its own (`data-awaits`, in `--sk-human`) while a conversation
// waits for the Director's answer. Hovering or focusing it opens its peek (`BoardAgentPeek`, in a popover; the open state goes out as `peek`: the agent, or "" once closed, so the page reads
// what it does only meanwhile); a click closes the peek and opens the panel. A presenter: it emits whom to talk to and whom is peeked at.
import type { BoardAgentWork, BoardPresence, BoardRecruit } from "../../utils/boardTeam";

const props = defineProps<{ recruit: BoardRecruit; presence?: BoardPresence; work?: BoardAgentWork | null; held?: boolean }>();
const emit = defineEmits<{ open: [agent: string]; peek: [agent: string]; talk: [agent: string] }>();
const tongue = useTongue();
const peeking = ref(false);
// `held`: a panel is open (the page says so): it is the answer, so no peek opens over it, and the face that opened it is not peeked at again by the focus it keeps.
const setPeek = (on: boolean) => {
  if (on && props.held) return;
  peeking.value = on;
  emit("peek", on ? props.recruit.agent : "");
};
const label = computed(() => boardRecruitText(props.recruit, props.presence, tongue.value));
const own = computed(() => (props.work?.agent === props.recruit.agent ? props.work : null));
const click = () => { setPeek(false); emit("open", props.recruit.agent); };
</script>

<template>
  <UPopover :open="peeking && !held" mode="hover" :open-delay="220" :close-delay="90" :content="{ side: 'bottom', align: 'center' }" @update:open="setPeek">
    <button type="button" class="recruit-avatar" :data-presence="presence" :data-awaits="recruit.awaits || undefined" :aria-label="label" :aria-describedby="peeking ? `peek-${recruit.agent}` : undefined" data-test="board-recruit-pill" @click="click">
      <BasePersonaFace :persona="{ id: recruit.agent, name: recruit.agent_name, has_face: recruit.has_face }" size="m" />
    </button>
    <template #content><BoardAgentPeek :recruit="recruit" :presence="presence" :work="own" @talk="(a: string) => { setPeek(false); $emit('talk', a); }" /></template>
  </UPopover>
</template>
