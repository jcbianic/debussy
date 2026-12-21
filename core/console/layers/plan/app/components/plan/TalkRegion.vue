<script setup lang="ts">
const recruit = defineModel<string>("recruit", { default: "" });
const { t } = useI18n();
const team = usePlanTeam();
const spoken = computed(() => team.recruits.value.find((r) => r.agent === recruit.value));
const talk = usePlanTalk(() => (spoken.value ? recruit.value : ""), () => t("plan.title"));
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
