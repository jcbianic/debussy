<script setup lang="ts">
// The instance master's pill, in the header on every page: its crown, then, once a subject has made it born, the face and name of the
// persona on duty and what is at work (subjects running, messages waiting); « à démarrer », no face, no name, before. Its popover is
// the MasterPanel. A presenter: the reads and the act are the shell's.
import type { Persona } from "~/utils/persona";
import type { InstanceSession } from "../../utils/instance";

const props = defineProps<{ sessions: readonly InstanceSession[]; persona: Persona | null; busy: boolean; failure: string; now: number }>();
const draft = defineModel<string>({ required: true });
const emit = defineEmits<{ start: [] }>();
const open = ref(false);
const text = computed(() => masterText(props.sessions));
const broken = ref(false);
watch(() => props.persona?.id, () => { broken.value = false; });
function start() { open.value = false; emit("start"); }
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-master" data-test="master-pill" :aria-label="`Instance Master : ${text}`">
      <template v-if="sessions.length">
        <img v-if="persona?.has_face && !broken" class="instance-master__face" :src="agentFaceUrl(persona.id)" alt="" @error="broken = true">
        <span v-else class="instance-master__face instance-master__initial" aria-hidden="true">{{ persona ? personaInitial(persona) : "" }}</span>
      </template>
      <UIcon v-else name="i-lucide-crown" class="icon-s instance-master__crown" />
      <span class="instance-master__label" data-test="master-name">{{ sessions.length ? personaName(persona ?? undefined) : "Instance Master" }}</span>
      <small class="instance-master__text" data-test="master-text">{{ text }}</small>
    </button>
    <template #content>
      <InstanceMasterPanel v-model="draft" :sessions="sessions" :busy="busy" :failure="failure" :now="now" @start="start" @close="open = false" />
    </template>
  </UPopover>
</template>
