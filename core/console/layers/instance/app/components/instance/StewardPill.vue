<script setup lang="ts">
import type { Persona } from "~/utils/persona";
import type { InstanceSession } from "../../utils/instance";

const props = defineProps<{ sessions: readonly InstanceSession[]; persona: Persona | null; agent: Persona | null; busy: boolean; failure: string; clock: () => number }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
const emit = defineEmits<{ start: [] }>();
const tongue = useTongue();
const open = ref(false);
const speaks = computed(() => props.persona ?? props.agent);   // who the newest subject speaks with, else who will: the agent of the instance's post
const said = computed(() => stewardSaid(speaks.value, props.sessions, tongue.value));
function start() { open.value = false; emit("start"); }
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-steward" data-test="steward-pill" :aria-label="said" :title="said">
      <BasePersonaFace v-if="sessions.length" :persona="persona" size="s" />
      <UIcon v-else name="i-lucide-message-circle" class="icon-s instance-steward__icon" />
      <span class="instance-steward__label" data-test="steward-name">{{ stewardNamed(speaks, tongue) }}</span>
      <small v-if="sessions.length" class="instance-steward__text" data-test="steward-text">{{ stewardText(sessions, tongue) }}</small>
    </button>
    <template #content>
      <InstanceStewardPanel v-model="draft" v-model:files="files" :sessions="sessions" :busy="busy" :failure="failure" :now="clock()" @start="start" @close="open = false" />
    </template>
  </UPopover>
</template>
