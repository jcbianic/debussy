<script setup lang="ts">
// Plugging a library in, in two steps (ADR 0076): the source the Director writes, read by the brick (a Git repository: cloned, its skills
// listed); then, once `plugged` says it is, the skills it offers, from which the Director picks those to pull (none: it stays plugged,
// giving nothing). Presenter: the page plugs and pulls (useSkills).
import type { LibrarySkill } from "../../utils/agentSkills";

const props = defineProps<{ plugged: string; offered: LibrarySkill[]; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
const source = defineModel<string>("source", { default: "" });
const emit = defineEmits<{ plug: [source: string]; pull: [names: string[]] }>();
const picked = ref<string[]>([]);
watch(() => props.plugged, () => { picked.value = []; });
const pick = (name: string, on: boolean) => { picked.value = on ? [...picked.value, name] : picked.value.filter((n) => n !== name); };
const submit = () => (props.plugged ? emit("pull", picked.value) : emit("plug", toSourceRequest(source.value)));
const label = computed(() => (!props.plugged ? "Lire la bibliothèque" : picked.value.length ? `Tirer ${picked.value.length} skill${picked.value.length > 1 ? "s" : ""}` : "Fermer sans rien tirer"));
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="plugged ? `Tirer de ${plugged}` : 'Brancher une bibliothèque'" trigger="Brancher une bibliothèque" trigger-icon="i-lucide-plug"
                  :submit="label" :busy="busy" :error="error" :ready="!!plugged || !!toSourceRequest(source)" data-test="skills-plug-open" @submit="submit">
    <template v-if="!plugged">
      <p class="agent-title">Un dépôt Git : « owner/repo » ou son adresse. Chaque SKILL.md qu'il contient est un skill qu'il propose ; rien n'est donné à un agent à cette étape.</p>
      <UInput v-model="source" placeholder="owner/repo, ou https://…" aria-label="La bibliothèque" data-test="skills-plug-source" />
    </template>
    <template v-else>
      <p class="agent-title">Tirer un skill l'inscrit à sa version dans skills.toml ; vous pourrez en tirer d'autres plus tard.</p>
      <ul v-if="offered.length" class="skills-list" role="list">
        <li v-for="s in offered" :key="s.name" data-test="skills-plug-offered">
          <BaseCheck :model-value="picked.includes(s.name)" @update:model-value="pick(s.name, $event)"><b>{{ s.name }}</b> <span class="agent-title">{{ s.description }}</span></BaseCheck>
        </li>
      </ul>
      <BaseEmpty v-else>Elle ne propose rien que l'instance n'ait déjà.</BaseEmpty>
    </template>
  </BaseFormDialog>
</template>
