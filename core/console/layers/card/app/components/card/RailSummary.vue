<script setup lang="ts">
// The head of a card's rail, what a glance asks: what it is doing or awaiting (its live jobs listed under, with the gesture that answers it, when the Director is
// the one awaited, or a pull request waits to be opened), where it is on its course, and what it cost. The brick computed all of it.
import type { CardDetail, CardLinkState } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ detail: CardDetail; links: Readonly<Record<number, CardLinkState>>; clock: () => number }>();
const emit = defineEmits<{ open: [tab: string]; decide: [] }>();
/** The gesture: the tab where it is answered or decided opens; a decision also unfolds the verdict band. */
function act() {
  emit("open", action.value!.tab!);
  if (action.value!.decide) emit("decide");
}
const activity = computed(() => tileActivity(props.detail.activity.word, tongue.value));
const title = computed(() => activity.value.label || props.detail.card.state);
const sub = computed(() => tileAwaitedText(props.detail, tongue.value) || props.detail.activity.failure || tileWait(props.detail.activity, tongue.value) || props.detail.activity.progress);
const jobs = computed(() => props.detail.activity.jobs.map((j) => ({
  job: j,
  text: j.started_at ? jobTimes(j, props.clock(), tongue.value) : t("card.rail.jobs.queued", { place: j.place, span: jobSpan(j, props.clock(), tongue.value) }),
  long: jobLong(j, props.clock()) || undefined,
})));
// The times it says, from the page's clock in computeds: a tick redraws the summary only when a word changes.
const since = computed(() => (props.detail.activity.since ? tileSince(props.detail.activity, props.clock(), tongue.value) : ""));
const action = computed(() => cardRailAction(props.detail, props.links, tongue.value));
const course = computed(() => cardRailCourse(props.detail.course));
const steps = computed(() => props.detail.course.flatMap((g) => g.steps));
</script>

<template>
  <section class="rail-summary" :data-word="detail.activity.word" :aria-label="t('card.rail.where')" data-test="rail-summary">
    <p class="rail-summary__title" data-test="rail-activity">
      <UIcon :name="activity.icon" class="icon-s" /><b>{{ title }}</b>
      <small v-if="detail.activity.since">{{ since }}</small>
    </p>
    <p v-if="sub" class="rail-summary__sub" data-test="rail-sub">{{ sub }}</p>
    <p v-if="detail.card.learns" class="rail-summary__sub" data-test="card-learns">
      <i18n-t keypath="card.rail.learns" tag="span"><template #name><NuxtLink :to="agentPath(detail.card.learns)"><b>{{ detail.card.learns_name }}</b></NuxtLink></template></i18n-t>
    </p>
    <p v-if="detail.card.asked_from" class="rail-summary__sub" data-test="card-asked-from">
      <template v-if="detail.card.asked_from === 'instance'">{{ t("card.rail.askedInstance") }}</template>
      <i18n-t v-else keypath="card.rail.asked" tag="span"><template #name><b>{{ detail.card.asked_from_name }}</b></template></i18n-t>
    </p>
    <p v-if="detail.card.routine" class="rail-summary__sub" data-test="card-routine">
      <i18n-t keypath="card.rail.routine" tag="span"><template #id><NuxtLink :to="boardRoutinesPath(detail.card.board, detail.card.routine)"><b>{{ detail.card.routine }}</b></NuxtLink></template></i18n-t>
    </p>
    <ul v-if="jobs.length" class="rail-jobs" :aria-label="t('card.rail.jobs.list')" data-test="rail-jobs">
      <li v-for="j in jobs" :key="j.job.id">
        <NuxtLink :to="jobPath(j.job.id)" :data-long="j.long" data-test="rail-job">
          <UIcon name="i-lucide-cog" class="icon-s" /><b>{{ t("shell.job.label", { id: j.job.id }) }}</b>
          <span class="num rail-jobs__times">{{ j.text }}</span>
          <code>{{ j.job.command }}</code>
        </NuxtLink>
      </li>
    </ul>
    <template v-if="action">
      <a v-if="action.href" :href="action.href" target="_blank" rel="noopener noreferrer" class="rail-summary__go" data-test="rail-action">{{ action.label }} <UIcon name="i-lucide-external-link" /></a>
      <UButton v-else size="sm" color="primary" :label="action.label" data-test="rail-action" @click="act" />
    </template>
    <div v-if="course" class="rail-summary__course" data-test="rail-course">
      <span class="rail-steps" aria-hidden="true"><i v-for="s in steps" :key="s.state" :data-status="s.status" /></span>
      <span><b>{{ course.label }}</b> <small class="num">{{ t("card.rail.step", { at: course.at, of: course.of }) }}</small></span>
    </div>
    <p class="rail-summary__cost"><small>{{ t("card.rail.cost") }}</small><b class="num" data-test="rail-total">{{ usd(detail.activity.cost_usd) }}</b></p>
  </section>
</template>
