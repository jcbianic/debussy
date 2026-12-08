<script setup lang="ts">
// A skill as a tile (ADR 0066): its source (and folder), state, name and description cut to two lines. The name is the button that opens it,
// its ::after covering the tile; the `act` slot sits above, so no button holds another. Presenter: it knows no agent and no mode.
import type { LibrarySkill } from "../../utils/agentSkills";

defineProps<{ name: string; skill: LibrarySkill | null; folder?: string; tone?: "bad" | "warn" }>();
defineEmits<{ open: [] }>();
const tongue = useTongue();
const { t } = useI18n();
</script>

<template>
  <article class="agent-skill-tile" :data-tone="tone" data-test="skill-tile">
    <p v-if="skill" class="agent-skill-tile__source" data-test="skill-tile-source">{{ folder ? `${skill.source} / ${folder}` : skill.source }}</p>
    <h4 class="agent-skill-tile__head">
      <button v-if="skill" type="button" class="agent-skill-name agent-skill-tile__open" aria-haspopup="dialog" :data-skill="name" @click="$emit('open')">{{ name }}</button>
      <span v-else class="agent-skill-name">{{ name }}</span>
      <BasePill v-if="skill?.form === 'plugin'" tone="neutral" data-test="skill-tile-plugin">{{ tongue.t("agent.skills.form.plugin") }}</BasePill>
      <BasePill v-if="skill" :tone="skillState(skill, tongue).tone">{{ skillState(skill, tongue).label }}</BasePill>
    </h4>
    <p v-if="skill?.description" class="agent-skill-tile__description">{{ skill.description }}</p>
    <p v-if="skill?.form === 'plugin'" class="agent-skill-tile__brings" data-test="skill-tile-brings">{{ skillBrings(skill, tongue) }}</p>
    <p class="agent-skill-tile__meta" data-test="skill-tile-meta"><slot name="meta" /></p>
    <div class="agent-skill-tile__act" data-test="skill-tile-act"><slot name="act" /></div>
  </article>
</template>
