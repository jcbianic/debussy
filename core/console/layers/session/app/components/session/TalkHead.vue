<script setup lang="ts">
import type { Persona } from "~/utils/persona";
import type { TalkHeadView } from "../../utils/talkHead";
const { usd } = useFormat();

const props = defineProps<{ head: TalkHeadView; persona: Persona | null; agentTo: string; busy: boolean; retitleFailure: string; sessionTo?: string }>();
defineEmits<{ retitle: [title: string]; dismiss: [] }>();
const { t } = useI18n();
const ended = computed(() => (props.head.kind === "done" ? t("session.head.done") : props.head.kind === "dropped" ? t("session.head.dropped") : props.head.kind === "archived" ? t("session.head.archived") : ""));
const more = computed(() => [[
  ...(props.sessionTo ? [{ label: t("session.head.session"), icon: "i-lucide-arrow-up-right", to: props.sessionTo }] : []),
  ...(props.persona && props.agentTo ? [{ label: props.persona.name, icon: "i-lucide-user", to: props.agentTo }] : []),
  ...(props.head.cost !== null ? [{ label: usd(props.head.cost), icon: "i-lucide-coins", disabled: true }] : []),
]].filter((g) => g.length));
</script>

<template>
  <header class="talk-head" :data-kind="head.kind" :data-working="head.working || undefined" data-test="talk-head">
    <NuxtLink v-if="persona && agentTo" :to="agentTo" class="talk-head__who" data-test="talk-head-agent">
      <span class="talk-head__face"><BasePersonaFace :persona="persona" /><slot name="mark" /></span>
      <span class="talk-head__name">{{ persona.name }}</span>
    </NuxtLink>
    <span v-else class="talk-head__who" data-test="talk-head-agent">
      <span class="talk-head__face"><BasePersonaFace v-if="persona" :persona="persona" /><slot name="mark" /></span>
      <span v-if="persona" class="talk-head__name">{{ persona.name }}</span>
    </span>
    <span v-if="head.kind === 'live'" class="talk-head__state" data-test="talk-head-state">{{ head.working ? t('session.head.working') : t('session.head.quiet') }}</span>
    <h2 class="talk-head__title">
      <span v-if="head.kind === 'new'" class="talk-head__fresh" data-test="talk-head-fresh">{{ t('session.head.fresh') }}</span>
      <SessionTitle v-else compact :title="head.title" :busy="busy" :failure="retitleFailure" @save="$emit('retitle', $event)" />
    </h2>
    <span v-if="ended" class="talk-head__tag" data-test="talk-head-end">{{ ended }}</span>
    <span v-if="head.full" class="talk-head__tag" data-test="talk-head-full">{{ t('session.head.full') }}</span>
    <span v-if="head.cost !== null" class="talk-head__cost num" data-test="talk-head-cost">{{ usd(head.cost) }}</span>
    <span class="talk-head__session"><slot name="session" /></span>
    <UDropdownMenu v-if="more.length" :items="more">
      <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-ellipsis" class="talk-head__more" :aria-label="t('session.head.more')" data-test="talk-head-more" />
    </UDropdownMenu>
    <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('session.head.close')" data-test="talk-head-close" @click="$emit('dismiss')" />
  </header>
</template>
