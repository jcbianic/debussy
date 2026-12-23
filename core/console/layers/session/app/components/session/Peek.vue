<script setup lang="ts">
// its id is copied (`copy`), never read
import type { SessionView } from "../../utils/sessions";
import type { Owners } from "~/utils/owner";
const { shortTime, usd } = useFormat();

const props = defineProps<{ session: SessionView; subSessions?: SessionView[]; now: number; owners?: Owners }>();
const emit = defineEmits<{ close: []; select: [id: string]; toggle: [id: string]; copy: [id: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { duration } = useFormat();
const facts = computed(() => {
  const s = props.session;
  const owner = sessionFor(s, props.owners ?? {}, tongue.value);
  return [
    { label: t("session.fact.title"), value: s.title },
    { label: t("session.fact.owner"), value: owner?.label ?? ownerSession(s), to: owner?.to },
    { label: t("session.fact.requester"), value: requesterShown(s.requester, s.requester_name, tongue.value) },
    { label: t("session.fact.model"), value: sessionModel(s, t("session.fact.modelUndeclared")) },
    { label: t("session.fact.cwd"), value: s.cwd, mono: true },
    s.agent_name ? { label: t("session.fact.agent"), value: s.agent_name, id: s.role } : { label: t("session.fact.role"), value: s.role },   // an agent's role is its id
    { label: t("session.fact.thread"), value: s.thread },
    { label: t("session.fact.runs"), value: s.runs },
    { label: t("session.fact.started"), value: shortTime(s.started_at) },
    { label: t("session.fact.duration"), value: duration(s.started_at, s.ended_at, props.now) },
    { label: t("session.fact.cost"), value: usd(s.cost_usd) },
  ];
});
</script>

<template>
  <div class="rail-tools">
    <span class="sess-peek__label">{{ t('session.peek.label') }}</span>
    <UButton size="xs" variant="ghost" color="neutral" icon="i-lucide-x" :aria-label="t('session.peek.close')" data-test="peek-close" @click="emit('close')" />
  </div>
  <div class="sess-peek" data-test="peek">
    <h2 class="sess-peek__name" :title="session.label || session.name">{{ session.label || session.name }}</h2>
    <p class="sess-peek__status"><SessionStatus :status="session.status" :pending="session.pending" /><small v-if="session.archived" class="sess-tag">{{ t('session.archived') }}</small><BaseCopyId :id="session.id" @copy="(id) => emit('copy', id)" /></p>
    <BaseFacts :facts="facts" @copy="(id) => emit('copy', id)" />
  </div>
  <BaseFold v-if="session.sub_sessions" name="session-peek-subsessions" :title="t('session.peek.subSessions')" icon="i-lucide-git-fork" :count="session.sub_sessions">
    <ul v-if="subSessions" class="sess-subs" data-test="sub-sessions">
      <li v-for="c in subSessions" :key="c.id">
        <button type="button" @click="emit('select', c.id)"><SessionStatus :status="c.status" /><span class="sess-subs__name" :title="c.label || c.name">{{ c.label || c.name }}</span></button>
        <span class="num">{{ usd(c.cost_usd) }}</span>
      </li>
    </ul>
    <button v-else type="button" class="sess-subs__show" @click="emit('toggle', session.id)">{{ t('session.peek.show') }}</button>
  </BaseFold>
  <div class="sess-peek__actions">
    <UButton :to="sessionPath(session)" icon="i-lucide-arrow-up-right" data-test="open">{{ t('session.peek.open') }}</UButton>
  </div>
</template>
