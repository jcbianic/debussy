<script setup lang="ts">
import type { CardDetail, CardLinkState } from "../../utils/cards";
const { usd } = useFormat();

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ detail: CardDetail; links: Readonly<Record<number, CardLinkState>>; clock: () => number }>();
const emit = defineEmits<{ open: [tab: string]; decide: [] }>();
function act() {
  emit("open", action.value!.tab!);
  if (action.value!.decide) emit("decide");
}
const activity = computed(() => tileActivity(props.detail.activity.word, tongue.value));
const theirs = computed(() => tileTheirs(props.detail));
const follows = computed(() => cardFollows(props.detail));
const title = computed(() => (follows.value ? t("card.split.follows") : theirs.value ? t("shell.tile.awaitsOther", { name: props.detail.card.director_name }) : activity.value.label || props.detail.card.state_label || props.detail.card.state));
const reports = computed(() => (tileAwaitedText(props.detail, tongue.value) || props.detail.activity.failure ? [] : tileReports(props.detail.activity)));
const sub = computed(() => (follows.value ? cardSplitText(follows.value, tongue.value) : "") || cardStalled(props.detail, tongue.value) || tileAwaitedText(props.detail, tongue.value) || props.detail.activity.failure || tileWait(props.detail.activity, tongue.value) || props.detail.activity.progress);
const jobs = computed(() => props.detail.activity.jobs.map((j) => ({
  job: j,
  text: j.started_at ? jobTimes(j, props.clock(), tongue.value) : t("card.rail.jobs.queued", { place: j.place, span: jobSpan(j, props.clock(), tongue.value) }),
  long: jobLong(j, props.clock()) || undefined,
})));
// The times it says, from the page's clock in computeds: a tick redraws the summary only when a word changes.
const since = computed(() => (props.detail.activity.since ? tileSince(props.detail, props.clock(), tongue.value) : ""));
const action = computed(() => cardRailAction(props.detail, props.links, tongue.value));
const course = computed(() => cardRailCourse(props.detail.course));
const steps = computed(() => props.detail.course.flatMap((g) => g.steps));
</script>

<template>
  <section class="rail-summary" :data-word="follows ? 'follows' : theirs ? 'theirs' : detail.activity.word" :aria-label="t('card.rail.where')" data-test="rail-summary">
    <p class="rail-summary__title" data-test="rail-activity">
      <UIcon :name="follows ? 'i-lucide-split' : theirs ? 'i-lucide-user' : activity.icon" class="icon-s" /><b>{{ title }}</b>
      <small v-if="detail.activity.since && !follows">{{ since }}</small>
    </p>
    <p v-if="reports.length" class="rail-summary__sub" data-test="rail-sub">
      <i18n-t keypath="shell.tile.wait.delegation" tag="span" :plural="reports.length" scope="global">
        <template #who><template v-for="(r, i) in reports" :key="r.session">{{ i ? ", " : "" }}<NuxtLink :to="sessionPath({ id: r.session })" :title="r.mission || undefined" data-test="rail-report">{{ r.name }}</NuxtLink></template></template>
      </i18n-t>
    </p>
    <p v-else-if="sub" class="rail-summary__sub" data-test="rail-sub">{{ sub }}</p>
    <p v-if="detail.card.learns" class="rail-summary__sub" data-test="card-learns">
      <i18n-t keypath="card.rail.learns" tag="span"><template #name><NuxtLink :to="agentPath(detail.card.learns)"><b>{{ detail.card.learns_name }}</b></NuxtLink></template></i18n-t>
    </p>
    <p v-if="detail.card.asked_from" class="rail-summary__sub" data-test="card-asked-from">
      <template v-if="detail.card.asked_from === 'instance'">{{ t("card.rail.askedInstance") }}</template>
      <i18n-t v-else keypath="card.rail.asked" tag="span"><template #name><b>{{ detail.card.asked_from_name }}</b></template></i18n-t>
    </p>
    <p v-if="detail.card.routine && !detail.picked" class="rail-summary__sub" data-test="card-routine">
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
      <UButton v-else size="sm" :color="action.theirs ? 'neutral' : 'primary'" :variant="action.theirs ? 'outline' : 'solid'" :label="action.label" data-test="rail-action" @click="act" />
    </template>
    <div v-if="course" class="rail-summary__course" data-test="rail-course">
      <span class="rail-steps" aria-hidden="true"><i v-for="s in steps" :key="s.state" :data-status="s.status" /></span>
      <span><b>{{ course.label }}</b> <small class="num">{{ t("card.rail.step", { at: course.at, of: course.of }) }}</small></span>
    </div>
    <p class="rail-summary__cost"><small>{{ t("card.rail.cost") }}</small><b class="num" data-test="rail-total">{{ usd(detail.activity.cost_usd) }}</b></p>
  </section>
</template>
