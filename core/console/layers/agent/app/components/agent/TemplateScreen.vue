<script setup lang="ts">
// pulling the avatar is another act, never a consequence
import type { AgentPreview } from "../../utils/library";

const props = defineProps<{ screen: AgentPreview | null; busy?: boolean; error?: string; pulled?: string; held?: string }>();
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ pull: []; avatar: [name: string]; plug: [source: string] }>();
const { t } = useI18n();
const blocked = computed(() => !props.screen || screenBlocked(props.screen));
const held = computed(() => !!props.held);
const done = computed(() => !!props.pulled);
const list = (items: readonly string[]) => (items.length ? items.join(", ") : t("agent.templateScreen.none"));
</script>

<template>
  <BaseFormDialog v-if="screen" v-model:open="open" :title="held ? t('agent.templateScreen.compare', { word: screen.word, name: props.held! }) : t('agent.templateScreen.title', { word: screen.word })" :submit="t('agent.templateScreen.pull')"
                  :busy="busy" :error="error" :ready="!blocked && !done && !held" @submit="$emit('pull')">
    <div class="template-screen" data-test="template-screen">
      <p class="agent-title">{{ t("agent.templateScreen.from", { word: screen.word, source: screen.source, version: screen.version }) }}</p>
      <dl class="template-screen__grants">
        <dt>{{ t("agent.templateScreen.model") }}</dt><dd>{{ screen.model || "—" }}</dd>
        <dt>{{ t("agent.templateScreen.effort") }}</dt><dd>{{ screen.effort || "—" }}</dd>
        <dt>{{ t("agent.templateScreen.allowed") }}</dt><dd class="mono">{{ list(screen.allowed_tools ?? []) }}</dd>
        <dt>{{ t("agent.templateScreen.denied") }}</dt><dd class="mono">{{ list(screen.disallowed_tools ?? []) }}</dd>
        <dt>{{ t("agent.templateScreen.owns") }}</dt><dd class="mono">{{ list(screen.owns ?? []) }}</dd>
        <dt>{{ t("agent.templateScreen.skills") }}</dt>
        <dd>
          <template v-if="screen.skills_needed?.length">
            <span v-for="s in screen.skills_needed" :key="s.name" class="template-screen__item">
              <BasePill v-if="s.state === 'to_pin'" tone="active" data-test="screen-skill-to-pin">{{ t("agent.templateScreen.skillToPin", { name: s.name, version: s.version }) }}</BasePill>
              <template v-else-if="s.state === 'to_plug'">
                <BasePill tone="warn" data-test="screen-skill-to-plug">{{ t("agent.templateScreen.skillToPlug", { name: s.name }) }}</BasePill>
                <UButton v-for="src in s.sources" :key="src" type="button" size="xs" color="neutral" variant="outline" icon="i-lucide-plug" :label="t('agent.templateScreen.plug', { source: src })" :disabled="busy" data-test="screen-plug" @click="$emit('plug', src)" />
              </template>
              <BasePill v-else-if="s.state === 'unknown'" tone="warn" data-test="screen-skill-unknown">{{ t("agent.templateScreen.skillUnknown", { name: s.name }) }}</BasePill>
              <span v-else class="mono">{{ s.name }}</span>
            </span>
          </template>
          <template v-else>{{ t("agent.templateScreen.none") }}</template>
        </dd>
        <dt>{{ t("agent.templateScreen.commands") }}</dt>
        <dd>
          <template v-if="screen.commands?.length">
            <span v-for="(c, i) in screen.commands" :key="i" class="template-screen__item template-screen__item--line">
              <BasePill v-if="c.wrong" tone="bad" data-test="screen-wrong"><span class="mono">{{ c.command }}{{ c.options.length ? ` ${c.options.join(" ")}` : "" }}</span> · {{ t("agent.templateScreen.wrong", { why: c.wrong }) }}</BasePill>
              <span v-else class="mono">{{ c.command }}{{ c.options.length ? ` ${c.options.join(" ")}` : "" }}</span>
            </span>
          </template>
          <template v-else>{{ t("agent.templateScreen.none") }}</template>
        </dd>
        <dt>{{ t("agent.templateScreen.face") }}</dt>
        <dd>
          <span v-if="!screen.face">—</span>
          <span v-else-if="!screen.face_missing" class="mono">{{ screen.face }}</span>
          <template v-else>
            <span>{{ t("agent.templateScreen.faceMissing", { face: screen.face }) }}</span>
            <UButton v-if="screen.face_offer" type="button" size="xs" color="neutral" variant="outline" icon="i-lucide-download" :label="t('agent.templateScreen.pullAvatar', { name: screen.face_offer })" :disabled="busy" data-test="screen-pull-avatar" @click="$emit('avatar', screen.face_offer)" />
            <span v-else class="agent-title">{{ t("agent.templateScreen.noOffer") }}</span>
          </template>
        </dd>
      </dl>
      <p v-if="done" data-test="screen-pulled">
        <NuxtLink :to="`/agents/${pulled}?persona=pick`" class="agent-link" data-test="screen-associate">{{ t("agent.persona.associate") }}</NuxtLink>
      </p>
      <UAlert v-if="blocked" color="error" variant="subtle" :title="t('agent.templateScreen.blocked')" data-test="screen-blocked" />
      <template v-if="held">
        <p class="agent-title" data-test="screen-held">{{ screen.gap?.length ? t("agent.templateScreen.gap", { name: props.held! }) : t("agent.templateScreen.same", { name: props.held! }) }}</p>
        <BaseDiff v-if="screen.gap?.length" :lines="screen.gap" data-test="screen-gap" />
      </template>
      <p class="agent-title">{{ held ? t("agent.templateScreen.template") : t("agent.templateScreen.file") }}</p>
      <pre class="template-screen__text mono" data-test="screen-text">{{ screen.text }}</pre>
    </div>
  </BaseFormDialog>
</template>
