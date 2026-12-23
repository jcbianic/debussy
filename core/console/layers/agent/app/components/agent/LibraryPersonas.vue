<script setup lang="ts">
import type { PersonaView } from "../../utils/assignments";

defineProps<{ personas: PersonaView[]; busy?: boolean }>();
defineEmits<{ pull: [word: string]; source: [source: string] }>();
const { t } = useI18n();
const broken = reactive(new Set<string>());   // the faces that did not load: the initial takes their place
</script>

<template>
  <section class="skills-section" data-test="library-personas">
    <ul v-if="personas.length" class="library-people" role="list">
      <li v-for="p in personas" :key="p.word" class="library-person" data-test="library-persona">
        <img v-if="personaFace(p) && !broken.has(p.word)" :src="personaFace(p)" :alt="p.name" class="library-person__face" loading="lazy" @error="broken.add(p.word)">
        <span v-else class="library-person__face library-person__face--none" aria-hidden="true" data-test="library-persona-initial">{{ p.name.charAt(0).toUpperCase() }}</span>
        <div class="library-person__head">
          <b>{{ p.name }}</b>
          <BasePill :tone="p.state === 'offered' ? 'neutral' : 'ok'">{{ p.state === "offered" ? t("agent.libraryPersonas.offered") : p.state === "pulled" ? t("agent.libraryPersonas.pulled") : t("agent.libraryPersonas.own") }}</BasePill>
          <BasePill v-if="p.update" tone="warn" outline data-test="library-persona-update">{{ t("agent.libraryPersonas.moved") }}</BasePill>
          <BaseLibraryBy v-if="p.source" :source="p.source" @source="$emit('source', $event)" />
        </div>
        <UButton v-if="p.state === 'offered'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="library-persona-pull" @click="$emit('pull', p.word)" />
        <p class="library-person__text" :data-none="p.personality ? undefined : ''" data-test="library-persona-personality">{{ p.personality || t("agent.libraryPersonas.noPersonality") }}</p>
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.libraryPersonas.none") }}</BaseEmpty>
  </section>
</template>
