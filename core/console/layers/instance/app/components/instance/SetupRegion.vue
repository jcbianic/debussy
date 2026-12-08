<script setup lang="ts">
// The region of the instance's setup (ADR 0117, ADR 0104 D3), on the Home (`mode="home"`: a strip, in place of the new instance's block) and on
// the Instance page (`mode="instance"`: a list). It reads where the instance stands through useInstanceSetup, once and after its acts, and
// draws nothing when the domain says it is not open. The next step has its act: a command to copy (the steward is drawn from a terminal), the
// button that opens the composer (never launches: § D5), the Library's pages, the boards. Once the proposal was asked, « Reprendre la
// conversation » leads to its session. It takes the mode, binds no key.
const props = defineProps<{ mode: "home" | "instance" }>();
const { setup, error, refresh, composing, draft, files, open, close, ask, asking, askFailure } = useInstanceSetup();
const { t } = useI18n();
const tongue = useTongue();
const toast = useToast();
const rows = computed(() => (setup.value ? setupRows(setup.value, tongue.value) : []));
const act = computed(() => (setup.value ? setupAct(setup.value) : ""));
const steward = computed(() => (setup.value ? setupSteward(setup.value) : "") || t("instance.setup.none"));
const resume = computed(() => (setup.value ? setupSession(setup.value) : ""));
async function copy() {
  const done = await copyText(SETUP_EQUIP);
  toast.add(done ? { title: t("instance.setup.equip.copied"), description: SETUP_EQUIP } : { title: t("instance.setup.equip.copyFailed"), description: SETUP_EQUIP, color: "error" });
}
</script>

<template>
  <section v-if="error && !setup" class="panel setup" :aria-label="t('instance.setup.label')" :data-mode="props.mode" data-test="setup-error">
    <p class="setup__invite">{{ t("instance.setup.error") }}</p>
    <UButton icon="i-lucide-refresh-cw" :label="t('instance.setup.retry')" data-test="setup-retry" @click="refresh()" />
  </section>
  <section v-else-if="setup?.open" class="panel setup" :aria-label="t('instance.setup.label')" :data-mode="props.mode" data-test="setup">
    <header class="setup__head">
      <h2 class="setup__title"><UIcon name="i-lucide-activity" class="icon-l" />{{ t("instance.setup.title") }}</h2>
      <span class="setup__count num" :aria-label="t('instance.setup.count', { n: setup.count })" data-test="setup-count"><b>{{ setup.count }}</b>/7</span>
    </header>
    <InstanceSetupSteps :rows="rows" :mode="props.mode" />
    <div class="setup__act" data-test="setup-act" :data-act="act || undefined">
      <template v-if="act === 'propose'">
        <i18n-t keypath="instance.setup.invite" tag="p" class="setup__invite" data-test="setup-invite"><template #name><i>{{ steward }}</i></template></i18n-t>
        <UButton icon="i-lucide-sparkles" :label="t('instance.setup.propose')" :aria-expanded="composing" aria-controls="setup-ask" data-next data-test="setup-propose" @click="composing ? close() : open()" />
        <div v-if="composing" id="setup-ask" class="setup__ask"><InstanceSetupAsk v-model="draft" v-model:files="files" :busy="asking" :failure="askFailure" @ask="ask" @close="close" /></div>
      </template>
      <template v-else-if="act === 'equip'">
        <p class="setup__invite">{{ t("instance.setup.equip.hint") }}</p>
        <button type="button" class="setup__cli" :title="t('instance.setup.equip.copy')" data-test="setup-equip" @click="copy"><UIcon name="i-lucide-terminal" class="icon-s" />{{ SETUP_EQUIP }}</button>
      </template>
      <NuxtLink v-else-if="act === 'board'" to="/library/boards" class="setup__go" data-test="setup-board"><UIcon name="i-lucide-kanban" class="icon-s" />{{ t("instance.setup.board") }}</NuxtLink>
      <NuxtLink v-else-if="act === 'agents'" to="/library/agents" class="setup__go" data-test="setup-agents"><UIcon name="i-lucide-users" class="icon-s" />{{ t("instance.setup.agents") }}</NuxtLink>
      <NuxtLink v-else-if="act === 'card'" to="/instance/boards" class="setup__go" data-test="setup-card"><UIcon name="i-lucide-square-plus" class="icon-s" />{{ t("instance.setup.card") }}</NuxtLink>
      <NuxtLink v-if="resume" :to="sessionPath({ id: resume })" class="setup__go" data-test="setup-resume">
        <UIcon name="i-lucide-messages-square" class="icon-s" /><i18n-t keypath="instance.setup.resume" tag="span"><template #name><i>{{ steward }}</i></template></i18n-t>
      </NuxtLink>
    </div>
  </section>
</template>
