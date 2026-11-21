<script setup lang="ts">
// The confirmation a steward's menu opens over its panel: relieving (a reason required, the keeper to relieve when a task steward has several,
// what its new session is told), suspending (what the post holds back from then on) or resuming (the notices that leave at once). It sends nothing:
// it emits `confirm`; the brick's refusal is shown in its own words, and what was typed stays. Presenter: the page holds the reason and the act.
import type { BoardKeeper, BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ kind: "" | "relieve" | "suspend" | "resume"; entry: BoardStewardState; stateLabel: string; now: number; busy: boolean; failure: string }>();
const reason = defineModel<string>("reason", { required: true });
const keeperName = defineModel<string>("keeper", { required: true });
const emit = defineEmits<{ close: []; confirm: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const open = computed({ get: () => !!props.kind, set: (v: boolean) => { if (!v) emit("close"); } });
const keeper = computed<BoardKeeper | undefined>(() => props.entry.keepers.find((k) => k.name === keeperName.value) ?? props.entry.keepers[0]);
const kept = computed(() => (keeper.value ? boardKeptText(keeper.value, tongue.value) : ""));
const held = computed(() => boardHeldCards(props.entry));
const due = computed(() => boardDueSoon(props.entry, props.now));
const former = computed(() => props.entry.agents.find((a) => a.name === keeper.value?.name)?.current?.name ?? "");
const title = computed(() => {
  if (props.kind === "relieve") return t("board.confirm.relieveTitle", { who: props.entry.kind === "task" ? keeper.value?.name ?? "" : props.entry.post.agents[0]?.agent ?? "" });
  if (props.kind === "suspend") return props.entry.kind === "task" ? t("board.confirm.suspendTask") : t("board.confirm.suspendStage", { state: props.stateLabel });
  return t("board.confirm.resumeTitle");
});
const ready = computed(() => props.kind !== "relieve" || !!reason.value.trim());
const submit = () => { if (ready.value) emit("confirm"); };
</script>

<template>
  <UModal v-if="kind" v-model:open="open" :title="title">
    <template #body>
      <form class="form-stack steward-confirm" :data-kind="kind" data-test="steward-confirm" @submit.prevent="submit">
        <template v-if="kind === 'relieve'">
          <ul>
            <li>{{ t('board.confirm.newSession') }}<template v-if="former"> ; <i18n-t keypath="board.confirm.archived" tag="span"><template #name><b>{{ former }}</b></template></i18n-t></template>.</li>
            <li data-test="steward-confirm-kept">{{ kept ? t('board.confirm.receives', { kept }) : t('board.confirm.keepsNone') }}</li>
            <li>{{ t('board.confirm.unchanged') }}</li>
          </ul>
          <fieldset v-if="entry.keepers.length > 1" class="steward-confirm__who" data-test="steward-confirm-keepers">
            <legend>{{ t('board.confirm.who') }}</legend>
            <label v-for="k in entry.keepers" :key="k.name"><input v-model="keeperName" type="radio" name="keeper" :value="k.name" :data-test="`steward-confirm-keeper-${k.name}`">{{ k.name }}</label>
          </fieldset>
          <UFormField :label="t('board.confirm.reason')">
            <UTextarea v-model="reason" class="field-wide" :placeholder="t('board.confirm.reasonExample')" autofocus data-test="steward-confirm-reason" />
          </UFormField>
        </template>
        <template v-else-if="kind === 'suspend'">
          <p data-test="steward-confirm-says"><i18n-t keypath="board.confirm.suspendSays" tag="span"><template #held><b>{{ t('board.confirm.held') }}</b></template></i18n-t><template v-if="due.length"> : {{ t('board.confirm.due', { n: due.length }, due.length) }} ({{ due.map((c) => t('board.stewards.cardNo', { n: c.card })).join(", ") }})</template> ; {{ t('board.confirm.leaveAtOnce') }}</p>
          <p>{{ t('board.confirm.working') }}<template v-if="entry.kind === 'task'"> {{ t('board.confirm.wholePost', { n: entry.keepers.length }, entry.keepers.length) }}</template></p>
          <p>{{ t('board.confirm.machineOnly') }}</p>
        </template>
        <template v-else>
          <p data-test="steward-confirm-says"><b>{{ t('board.confirm.resumeSays', { n: entry.held }, entry.held) }}</b><template v-if="held.length"> : {{ held.map((c) => `${t('board.stewards.cardNo', { n: c.card })} « ${c.title} »`).join(", ") }}</template>.</p>
          <p v-if="entry.kind === 'task'" data-test="steward-confirm-born">{{ t('board.confirm.born', { n: entry.pool }, entry.pool) }}</p>
        </template>
        <UAlert v-if="failure" color="error" variant="subtle" :title="failure" />
        <div class="steward-confirm__acts">
          <UButton :label="t('board.confirm.cancel')" color="neutral" variant="outline" data-test="steward-confirm-cancel" @click="$emit('close')" />
          <UButton type="submit" :label="kind === 'relieve' ? t('board.confirm.relieve') : kind === 'suspend' ? t('board.confirm.suspend') : t('board.confirm.resume')" :color="kind === 'resume' ? 'primary' : 'error'" :loading="busy" :disabled="!ready" data-test="steward-confirm-ok" />
        </div>
      </form>
    </template>
  </UModal>
</template>
