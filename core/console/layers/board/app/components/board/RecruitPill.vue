<script setup lang="ts">
import type { BoardAgentWork, BoardPresence, BoardRecruit } from "../../utils/boardTeam";

const props = defineProps<{ recruit: BoardRecruit; presence?: BoardPresence; work?: BoardAgentWork | null; held?: boolean }>();
const emit = defineEmits<{ open: [agent: string]; peek: [agent: string]; talk: [agent: string] }>();
const tongue = useTongue();
const peeking = ref(false);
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
