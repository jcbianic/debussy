<script setup lang="ts">
// A restart or an update, followed from the page. A restart's steps: asked, going on while the gateway and the console do not answer,
// back; then how it went. An update's six, from the `update` field the gateway composes (publication, alignment, preparation, ready, switch,
// done), with the route it takes, held (nothing takes the request: warn, nothing turns) or, when it did not get through, the step its reason
// names and the act that answers it: see the draft (a conflict), try again (a publication that failed). It closes once back.
import type { Phase, Transition, Updating } from "../../utils/instance";

const props = defineProps<{ transition: Transition; phase: Phase | null; update?: Updating | null; clock: () => number }>();
defineEmits<{ dismiss: []; draft: []; publish: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const up = computed(() => (props.transition.kind === "update" ? (props.update ?? null) : null));
const failed = computed(() => (up.value?.reason ? up.value : null));
const done = computed(() => up.value?.step === "done" && !up.value.reason);
const held = computed(() => !!up.value?.held && !failed.value && !done.value);
const back = computed(() => props.transition.phase === "back" || !!failed.value || done.value);
const outcome = computed<{ tone: string; text: string } | null>((before) => keepSame(before, outcomeNow()));   // from the page's clock, drawn again when what it says changes
function outcomeNow(): { tone: string; text: string } | null {
  if (failed.value) return { tone: "bad", text: reasonSaid(failed.value) };
  if (held.value) return { tone: "warn", text: t("instance.transition.heldWhy") };
  if (props.transition.kind === "update" ? done.value : props.transition.phase === "back") {
    return instanceLastRestart(props.phase, (iso) => ago(iso, props.clock()), tongue.value);
  }
  return null;
}
const tone = computed(() => outcome.value?.tone === "active" ? undefined : outcome.value?.tone);
const steps = computed(() => instanceTransitionSteps(props.transition, up.value, tongue.value));
const route = computed(() => (up.value?.target && !done.value ? up.value : null));
/** What the step going on says (the outcome says the rest, once held, failed or done). */
const line = computed(() => {
  const u = up.value;
  if (!u || outcome.value) return props.transition.phase === "down" ? t("instance.transition.down") : "";
  switch (u.step) {
    case "asked": return t("instance.transition.stepAsked");
    case "publishing": return `${t("instance.transition.stepPublishing")}${u.others ? ` ${t("instance.transition.carries", { n: u.others })}` : ""}`;
    case "aligning": return t("instance.transition.stepAligning", { pr: u.pr });
    case "preparing": return t("instance.transition.stepPreparing");
    default: return t("instance.transition.down");
  }
});

/** Why an update did not get through, in words: the reason, with the gateway's `why` as it came, and what is kept. */
function reasonSaid(u: Updating): string {
  const why = u.why ? t("instance.transition.whySuffix", { why: u.why }) : "";
  switch (u.reason) {
    case "conflict": return t("instance.transition.conflict", { kept: u.others ? t("instance.transition.pinKeptOthers", { n: u.others }) : t("instance.transition.pinKept") });
    case "failed": return t("instance.transition.failed", { why });
    case "align_refused": return t("instance.transition.alignRefused", { pr: u.pr, why });
    default: return t("instance.transition.cycle", { why });
  }
}
</script>

<template>
  <section class="instance-transition" :data-phase="back ? 'back' : transition.phase" :data-tone="held ? 'warn' : tone" :data-held="held || undefined" data-test="transition" aria-live="polite">
    <header class="instance-transition__head">
      <UIcon v-if="failed || (transition.kind === 'restart' && transition.phase === 'back' && phase?.state === 'failed')" name="i-lucide-circle-alert" class="icon-m" />
      <UIcon v-else-if="held" name="i-lucide-pause" class="icon-m" />
      <UIcon v-else-if="back" name="i-lucide-circle-check" class="icon-m" />
      <UIcon v-else name="i-lucide-loader" class="icon-m" data-spin />
      <b>{{ instanceTransitionTitle(transition, up, tongue) }}</b>
      <button v-if="back" type="button" class="instance-transition__close" :aria-label="t('instance.close')" data-test="transition-close" @click="$emit('dismiss')">
        <UIcon name="i-lucide-x" class="icon-s" />
      </button>
    </header>
    <p v-if="route" class="instance-transition__route" data-test="transition-route"><span class="mono">{{ route.running }} → {{ route.target }}</span> · {{ t("instance.transition.askedAgo", { ago: ago(route.asked_at, clock()) }) }}</p>
    <ol class="instance-steps">
      <li v-for="s in steps" :key="s.label" :data-state="s.state">
        <UIcon v-if="s.state === 'done'" name="i-lucide-check" class="icon-s" />{{ s.label }}
      </li>
    </ol>
    <p v-if="outcome" class="instance-transition__outcome" :data-tone="outcome.tone" data-test="transition-outcome">{{ outcome.text }}</p>
    <p v-else-if="line" class="instance-panel__hint" data-test="transition-line">{{ line }}</p>
    <div v-if="failed?.reason === 'conflict' || failed?.reason === 'failed'" class="instance-acts">
      <UButton v-if="failed.reason === 'conflict'" size="sm" color="neutral" variant="outline" icon="i-lucide-arrow-right" :label="t('instance.transition.seeDraft')" data-test="transition-draft" @click="$emit('draft')" />
      <UButton v-else size="sm" icon="i-lucide-refresh-cw" :label="t('instance.transition.retry')" data-test="transition-retry" @click="$emit('publish')" />
    </div>
  </section>
</template>
