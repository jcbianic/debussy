<script setup lang="ts">
// The delegations of a card at the end of its conversation (card 453): a block each, as long as the brick shows it (`Cards.delegations`: at work, or gave back and its owner has not read it). Its face,
// its name and its role, whom it works for when another delegation gave it, its state in a word and an icon and its time, what it was asked on a line, a link to its conversation. Read-only: nothing
// is written to a delegate from here. The one live status announces the transitions by name, never the time.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const tongue = useTongue();
const now = useNow();
const { delegations } = useCardDelegations(() => props.card);
const ordered = delegations;
const head = computed(() => delegationsHead(ordered.value, tongue.value));
const persona = (d: Delegation) => ({ id: d.agent, name: delegationName(d), has_face: d.has_face });
const first = (text: string) => text.split("\n").find((l) => l.trim())?.trim() ?? "";
// One block unfolded at a time (its steps are the session's own work region, read only while it is open).
const opened = ref("");
const toggle = (key: string) => { opened.value = opened.value === key ? "" : key; };
const panel = (i: number) => `deleg-${props.card}-${i}`;
const signature = computed(() => ordered.value.map((d) => `${d.key}:${d.state}`).join());
// What the live status says: every delegation in its state (what the server drew, so that hydration finds the same), then, as the states change, only the delegations whose state just changed.
const said = ref("");
const announced = (list: Delegation[]) => list.map((d) => delegationAnnounce(d, tongue.value)).join(". ");
const status = computed(() => said.value || announced(ordered.value));
watch(signature, (_, before) => {
  const was = new Set((before ?? "").split(",").filter(Boolean));
  const now = announced(ordered.value.filter((d) => !was.has(`${d.key}:${d.state}`)));
  if (now) said.value = now;   // a delegation that goes announces nothing
});
</script>

<template>
  <div v-if="ordered.length" class="deleg-tail" :data-live="ordered.some((d) => d.state === 'running') || undefined" :aria-label="t('card.delegations.label')" data-test="card-delegations">
    <div class="deleg-tail__label" data-test="card-delegations-head">
      <b>{{ t("card.delegations.title") }}</b>
      <span v-for="p in head" :key="p">{{ p }}</span>
    </div>
    <article v-for="(d, i) in ordered" :key="`${d.key}:${d.run}`" class="deleg" :data-state="d.state" :aria-label="t('card.delegations.block', { name: delegationName(d) })" data-test="card-delegation">
      <div class="deleg__head">
        <BasePersonaFace :persona="persona(d)" size="m" />
        <div class="deleg__who">
          <b class="deleg__name">{{ delegationName(d) }}</b>
          <span v-if="d.title" class="deleg__role">{{ d.title }}</span>
          <span v-if="delegationFor(d, tongue)" class="deleg__by"><UIcon name="i-lucide-corner-down-right" aria-hidden="true" />{{ delegationFor(d, tongue) }}</span>
        </div>
        <span class="deleg__state">
          <UIcon :name="delegationState(d, tongue).icon" aria-hidden="true" /><em>{{ delegationState(d, tongue).word }}</em>
          · <time :datetime="d.since">{{ delegationTime(d, now, tongue) }}</time><template v-if="d.state === 'done'"> · {{ usd(d.cost_usd) }}</template>
          <em v-if="delegationResumed(d, tongue)" class="deleg__resumed" data-test="card-delegation-resumed"><UIcon name="i-lucide-moon" aria-hidden="true" />{{ delegationResumed(d, tongue) }}</em>
        </span>
        <UButton :to="sessionPath({ id: d.session })" class="deleg__open" size="xs" color="neutral" variant="ghost" trailing-icon="i-lucide-arrow-up-right" :aria-label="t('card.delegations.openLabel', { name: delegationName(d) })" data-test="card-delegation-open"><span class="deleg__open-label">{{ t("card.delegations.open") }}</span></UButton>
      </div>
      <p class="deleg__ask" :title="d.ask" data-test="card-delegation-ask">{{ first(d.ask) }}</p>
      <button type="button" class="deleg__pill" :aria-expanded="opened === d.key" :aria-controls="panel(i)" data-test="card-delegation-toggle" @click="toggle(d.key)">
        <UIcon :name="opened === d.key ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" aria-hidden="true" />
        <template v-if="d.state === 'running'">
          <span class="deleg__doing" data-test="card-delegation-doing">{{ delegationDoing(d, tongue) }}</span>
          <em v-if="delegationQuiet(d, now)" class="deleg__quiet" data-test="card-delegation-quiet"><UIcon name="i-lucide-hourglass" aria-hidden="true" />{{ t("card.delegations.quiet") }}</em>
        </template>
        <span v-else-if="delegationHint(d)" class="deleg__hint" :title="d.state === 'done' ? d.said : d.failure" data-test="card-delegation-hint">{{ delegationHint(d) }}</span>
        <span v-else class="deleg__hint">{{ t("card.delegations.steps") }}</span>
      </button>
      <div v-if="opened === d.key" :id="panel(i)" class="deleg__steps" data-test="card-delegation-steps">
        <p class="deleg__ask-full" data-test="card-delegation-ask-full">{{ d.ask }}</p>
        <SessionWorkRegion :session="d.session" />
      </div>
      <p v-if="delegationWaiting(d, tongue)" class="deleg__after">{{ delegationWaiting(d, tongue) }}</p>
      <p v-else-if="delegationAfter(d, tongue)" class="deleg__after">{{ delegationAfter(d, tongue) }}</p>
    </article>
    <span class="deleg-tail__status" role="status" data-test="card-delegations-status">{{ status }}</span>
  </div>
</template>
