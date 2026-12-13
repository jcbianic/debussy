<script setup lang="ts">
// The region of the page Planification that shows the plan's team (`recruits` of `plans/plan.toml`, card 346): who the Director may ask for help, who waits for an answer, and a click that
// opens a conversation with one (`v-model:recruit`, the id: the page carries it in `?recrue=`, a region does not navigate). With a conversation open the list shrinks to faces, so the
// conversation has the room; with no team, it names the file and the line that declares one. It reads the team through usePlanTeam (read again after a message, never polled), binds no key.
const recruit = defineModel<string>("recruit", { default: "" });
const { t } = useI18n();
const tongue = useTongue();
const { recruits } = usePlanTeam();
const FILE = "plans/plan.toml";   // where the team is declared (data, not a message): the line to write is its first key
const SNIPPET = `# ${FILE}\nrecruits = ["ravel"]`;
const label = (r: { agent_name: string; title: string; awaits: boolean }) => t("plan.team.talk", { name: nameAndTitle({ name: r.agent_name, title: r.title }, "tip", tongue.value) }) + (r.awaits ? ` · ${t("plan.team.awaits")}` : "");
const persona = (r: { agent: string; agent_name: string; has_face: boolean }) => ({ id: r.agent, name: r.agent_name, has_face: r.has_face });
</script>

<template>
  <section class="plan-team" :aria-label="t('plan.team.fold')" data-test="plan-team">
    <div v-if="!recruits.length" class="plan-team__empty" data-test="plan-team-empty">
      <h3>{{ t("plan.team.emptyTitle") }}</h3>
      <p>{{ t("plan.team.emptyBody") }}</p>
      <pre class="plan-snippet">{{ SNIPPET }}</pre>
      <p>{{ t("plan.team.emptyPr") }}</p>
    </div>
    <div v-else-if="recruit" class="plan-team__faces" role="list" :aria-label="t('plan.team.label')">
      <button v-for="r in recruits" :key="r.agent" type="button" role="listitem" class="plan-team__face" :data-presence="r.working ? 'working' : 'quiet'" :data-awaits="r.awaits || undefined" :aria-current="r.agent === recruit" :title="label(r)" :aria-label="label(r)" data-test="plan-recruit-face" @click="recruit = r.agent">
        <BasePersonaFace :persona="persona(r)" size="m" />
      </button>
      <small>{{ t("plan.team.collapsed") }}</small>
    </div>
    <template v-else>
      <p class="plan-team__rights">{{ t("plan.team.rights") }}</p>
      <ul class="plan-recruits">
        <li v-for="r in recruits" :key="r.agent" class="plan-recruit" :data-presence="r.working ? 'working' : 'quiet'" :data-awaits="r.awaits || undefined">
          <button type="button" class="plan-recruit__talk" :aria-label="label(r)" data-test="plan-recruit" @click="recruit = r.agent">
            <span class="plan-recruit__face"><BasePersonaFace :persona="persona(r)" size="m" /></span>
            <span class="plan-recruit__text">
              <span class="plan-recruit__name">{{ r.agent_name }}<span class="plan-recruit__state">{{ r.working ? t("plan.team.working") : t("plan.team.quiet") }}</span></span>
              <BaseRole :title="r.title" :description="r.description" />
              <span v-if="r.awaits" class="plan-recruit__awaits">{{ t("plan.team.awaits") }}</span>
            </span>
          </button>
        </li>
      </ul>
      <p class="plan-team__source"><UIcon name="i-lucide-file" class="icon-s" /><i18n-t keypath="plan.team.source" tag="span"><template #file><code>{{ FILE }}</code></template></i18n-t></p>
    </template>
  </section>
</template>
