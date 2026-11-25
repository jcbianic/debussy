<script setup lang="ts">
// A persona written from a form (ADR 0096): its name, its face (an image the instance pulled, `avatars/…`, or the path it already has), its personality
// and, when it exists, its word, whose change is a rename (one act, file and line) that `save` carries as `to`. Presenter: the page writes. Removing is refused by the brick
// while an agent plays it, and says who.
import type { PersonaView } from "../../utils/assignments";

const props = defineProps<{ persona: PersonaView | null; faces: string[]; busy?: boolean; error?: string }>();
const emit = defineEmits<{ save: [word: string, name: string, face: string, personality: string, to: string]; drop: [word: string]; cancel: [] }>();
const name = ref(props.persona?.name ?? "");
const word = ref(props.persona?.word ?? "");
const face = ref(props.persona?.face ?? "");
const personality = ref(props.persona?.personality ?? "");
const choices = computed(() => (face.value && !props.faces.includes(face.value) ? [face.value, ...props.faces] : props.faces));
function submit() {
  const current = props.persona?.word ?? "";
  const to = current && word.value.trim() !== current ? word.value.trim() : "";   // a changed word is a rename, which the page does before it writes
  emit("save", current, name.value, face.value, personality.value, to);
}
</script>

<template>
  <form class="agent-role-edit" data-test="persona-form" @submit.prevent="submit">
    <UInput v-model="name" :maxlength="60" :placeholder="$t('agent.persona.name')" :aria-label="$t('agent.persona.name')" data-test="persona-name" />
    <UInput v-if="persona" v-model="word" :maxlength="32" :aria-label="$t('agent.persona.word')" data-test="persona-word" />
    <select v-model="face" :aria-label="$t('agent.persona.face')" data-test="persona-face">
      <option value="">{{ $t("agent.persona.noFace") }}</option>
      <option v-for="f in choices" :key="f" :value="f">{{ f }}</option>
    </select>
    <UTextarea v-model="personality" data-editor :rows="5" :placeholder="$t('agent.persona.personalityPlaceholder')" :aria-label="$t('agent.persona.personality')" data-test="persona-personality" />
    <p v-if="persona" class="agent-title">{{ $t("agent.persona.pulledNote") }}</p>
    <BaseNotice v-if="error" tone="bad" data-test="persona-form-error">{{ error }}</BaseNotice>
    <span class="agent-role-edit__acts">
      <UButton type="submit" size="sm" :loading="busy" :disabled="!name.trim()" :label="$t('agent.persona.save')" data-test="persona-save" />
      <UButton type="button" size="sm" color="neutral" variant="ghost" :disabled="busy" :label="$t('agent.persona.cancel')" data-test="persona-cancel" @click="emit('cancel')" />
      <UButton v-if="persona" type="button" size="sm" color="error" variant="ghost" :disabled="busy" :label="$t('agent.persona.drop')" data-test="persona-drop" @click="emit('drop', persona.word)" />
    </span>
  </form>
</template>
