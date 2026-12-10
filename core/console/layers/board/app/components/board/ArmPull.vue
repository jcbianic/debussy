<script setup lang="ts">
// The left of the « Depuis une PR » tab (card 442): the board's pull groups (to choose when there are several), the pull requests of the
// group read on GitHub, each with the card that arms or holds it (a row an armed card, a held branch or a fork makes cannot be chosen),
// and the address of one outside the list. Presenter: the region reads and arms (useBoardArmPull).
import type { BoardIssueGroup } from "../../utils/boardArming";
import { boardPullAddressReadable, boardPullChoosable, boardPullStateOf, boardPullStateText, type BoardPulls } from "../../utils/boardArmPull.ts";

const props = defineProps<{ groups: BoardIssueGroup[]; list: BoardPulls | null; reading: boolean; listFailure: string; addressFailure: string; chosen: string }>();
const group = defineModel<string>("group", { required: true });
const address = defineModel<string>("address", { required: true });
const emit = defineEmits<{ read: []; look: [address: string]; choose: [number: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const shown = computed(() => props.groups.find((g) => g.id === group.value) ?? props.groups[0]);
const tabs = computed(() => props.groups.map((g) => ({ id: g.id, label: g.label, tag: g.labels.join(", ") })));
const tab = computed({ get: () => shown.value?.id ?? "", set: (g: string) => { group.value = g; } });
function look() { if (boardPullAddressReadable(address.value)) emit("look", address.value); }
</script>

<template>
  <div class="board-arm__list">
    <template v-if="groups.length">
      <BaseSegmented v-if="groups.length > 1" v-model="tab" :options="tabs" :label="t('board.arm.pull.groupLabel')" data-test="board-pull-group" />
      <div class="board-arm__head">
        <p class="board-arm__criteria" data-test="board-pull-criteria">{{ shown?.criteria }}<span v-if="list"> — {{ list.repository }}</span></p>
        <UButton icon="i-lucide-refresh-cw" :label="t('board.arm.reread')" color="neutral" variant="ghost" size="xs" :loading="reading" data-test="board-pull-read" @click="emit('read')" />
      </div>
      <UAlert v-if="listFailure" color="error" variant="subtle" :title="listFailure" data-test="board-pull-list-failure" />
      <p v-else-if="!list" class="board-arm__empty">{{ t("board.arm.pull.reading") }}</p>
      <p v-else-if="!list.pulls.length" class="board-arm__empty" data-test="board-pull-none">{{ t("board.arm.pull.none", { labels: list.group.labels.join(", "), repository: list.repository }) }}</p>
      <ul v-else class="pull-list" data-test="board-pull-list">
        <li v-for="x in list.pulls" :key="x.number" :data-off="boardPullChoosable(x) ? undefined : true" :data-chosen="chosen === x.ref || undefined">
          <button type="button" class="pull-row" :disabled="!boardPullChoosable(x)" :aria-pressed="chosen === x.ref" :aria-description="x.why || undefined" data-test="board-pull-row" @click="emit('choose', x.number)">
            <span class="pull-row__top"><span :data-state="boardPullStateOf(x)" class="pull-row__state">{{ boardPullStateText(x, tongue) }}</span><span class="num">#{{ x.number }}</span><b>{{ x.title }}</b></span>
            <span class="pull-row__sub">@{{ x.author }} <span class="mono">{{ x.head }} → {{ x.base }}</span></span>
          </button>
          <div v-if="x.refusal" class="pull-row__mark" data-test="board-pull-mark">
            <span>{{ x.refusal }}</span>
            <NuxtLink v-if="x.card" :to="cardPath({ id: x.card })" data-test="board-pull-card">{{ t("board.arm.card", { id: x.card }) }}</NuxtLink>
            <template v-else>{{ x.why }}</template>
          </div>
        </li>
      </ul>
    </template>
    <p v-else class="board-arm__empty" data-test="board-pull-nogroup">{{ t("board.arm.pull.noGroup") }}</p>
    <div class="field" :class="{ 'board-arm__or': groups.length }">
      <label for="board-pull-address">{{ groups.length ? t("board.arm.pull.addressMore") : t("board.arm.pull.address") }}</label>
      <div class="field__row">
        <UInput id="board-pull-address" v-model="address" class="field__grow" :placeholder="t('board.arm.pull.addressPlaceholder')" :aria-invalid="!!addressFailure" autocomplete="off" spellcheck="false" data-test="board-pull-address" @keydown.enter.prevent="look" />
        <UButton :label="t('board.arm.pull.look')" color="neutral" variant="outline" :disabled="!boardPullAddressReadable(address)" data-test="board-pull-look" @click="look" />
      </div>
      <small>{{ t("board.arm.pull.addressHelp") }}</small>
      <UAlert v-if="addressFailure" color="error" variant="subtle" :title="addressFailure" data-test="board-pull-address-failure" />
    </div>
  </div>
</template>
