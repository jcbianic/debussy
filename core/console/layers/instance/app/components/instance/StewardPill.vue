<script setup lang="ts">
// The instance steward's pill, in the header on every page: its crown, then, once a subject has made it born, the face and name of the
// persona on duty and what is at work (subjects running, messages waiting); « à démarrer », no face, no name, before. Its popover is
// the StewardPanel. A presenter: the reads and the act are the shell's.
import type { Persona } from "~/utils/persona";
import type { InstanceSession } from "../../utils/instance";

const props = defineProps<{ sessions: readonly InstanceSession[]; persona: Persona | null; busy: boolean; failure: string; clock: () => number }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
const emit = defineEmits<{ start: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const open = ref(false);
const text = computed(() => stewardText(props.sessions, tongue.value));
function start() { open.value = false; emit("start"); }
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="instance-steward" data-test="steward-pill" :aria-label="t('instance.stewardPill.aria', { text })">
      <BasePersonaFace v-if="sessions.length" :persona="persona" size="s" />
      <UIcon v-else name="i-lucide-crown" class="icon-s instance-steward__crown" />
      <span class="instance-steward__label" data-test="steward-name">{{ sessions.length ? personaName(persona ?? undefined) : t("shell.crumbs.instance") }}</span>
      <small class="instance-steward__text" data-test="steward-text">{{ text }}</small>
    </button>
    <template #content>
      <InstanceStewardPanel v-model="draft" v-model:files="files" :sessions="sessions" :busy="busy" :failure="failure" :now="clock()" @start="start" @close="open = false" />
    </template>
  </UPopover>
</template>
