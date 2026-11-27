<script setup lang="ts">
// A skill as a card (ADR 0066): its source (and folder), state, name and description cut to two lines. The name is the button that opens it,
// its ::after covering the card; the `act` slot sits above, so no button holds another. Presenter: it knows no agent and no mode.
import type { LibrarySkill } from "../../utils/agentSkills";

defineProps<{ name: string; skill: LibrarySkill | null; folder?: string; tone?: "bad" | "warn" }>();
defineEmits<{ open: [] }>();
const tongue = useTongue();
</script>

<template>
  <article class="agent-skill-card" :data-tone="tone" data-test="skill-card">
    <p v-if="skill" class="agent-skill-card__source" data-test="skill-card-source">{{ folder ? `${skill.source} / ${folder}` : skill.source }}</p>
    <h4 class="agent-skill-card__head">
      <button v-if="skill" type="button" class="agent-skill-name agent-skill-card__open" aria-haspopup="dialog" :data-skill="name" @click="$emit('open')">{{ name }}</button>
      <span v-else class="agent-skill-name">{{ name }}</span>
      <BasePill v-if="skill" :tone="skillState(skill, tongue).tone">{{ skillState(skill, tongue).label }}</BasePill>
    </h4>
    <p v-if="skill?.description" class="agent-skill-card__description">{{ skill.description }}</p>
    <p class="agent-skill-card__meta" data-test="skill-card-meta"><slot name="meta" /></p>
    <div class="agent-skill-card__act" data-test="skill-card-act"><slot name="act" /></div>
  </article>
</template>
