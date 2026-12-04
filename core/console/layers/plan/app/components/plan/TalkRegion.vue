<script setup lang="ts">
// The region of the page Planification that converses with a recruit of the plan (card 346): the conversation as the agent's page draws it (`SessionTalkPane`, no file: the plan's route
// takes none), held in the rail beside the sorting, so that the Director sees what the recruit sorts while they talk. `v-model:recruit` is the agent shown ("" closes the panel): the page
// carries it in `?recrue=`, a region does not navigate. An id the team does not hold is told, with the file to edit, and nothing is read or sent for it. It acts through usePlanTalk; it binds no key.
const recruit = defineModel<string>("recruit", { default: "" });
const { t } = useI18n();
const team = usePlanTeam();
const spoken = computed(() => team.recruits.value.find((r) => r.agent === recruit.value));
const talk = usePlanTalk(() => (spoken.value ? recruit.value : ""), () => t("plan.title"));   // an id out of the team is read for nothing
const persona = computed(() => (spoken.value ? { id: spoken.value.agent, name: spoken.value.agent_name, has_face: spoken.value.has_face } : null));
const close = () => { recruit.value = ""; };
</script>

<template>
  <section v-if="recruit" class="plan-talk" :aria-label="t('plan.talk.fold')" data-test="plan-talk">
    <div v-if="!spoken" class="plan-talk__unknown" data-test="plan-talk-unknown">
      <BaseNotice tone="warn">{{ t("plan.talk.unknown", { id: recruit }) }}</BaseNotice>
      <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-x" :label="t('plan.talk.close')" data-test="plan-talk-close" @click="close" />
    </div>
    <SessionTalkPane v-else :title="talk.title.value" :conversations="talk.conversations.value" :session="talk.session.value" :selected="talk.selected.value" :fresh="talk.fresh.value" :persona="persona" :agent-to="agentPath(recruit)" :send="(text: string) => talk.tell(text)" :files="false" :context="talk.context.value" :speech="t('plan.talk.speech')" :placeholder="t('plan.talk.placeholder')" :start="t('plan.talk.start')" @pick="talk.pick" @begin="talk.begin" @retitled="talk.reload" @dismiss="close" />
  </section>
</template>
