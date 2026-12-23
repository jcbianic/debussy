<script setup lang="ts">
import type { BoardStays } from "../../utils/boardStats";

const props = defineProps<{ stays: BoardStays }>();
const { t } = useI18n();
const tongue = useTongue();
const rows = computed(() => boardStayRows(props.stays, tongue.value));
// A column no state fills is not drawn: a note says once why, under the table.
const compared = computed(() => rows.value.some((r) => r.delta?.label));
const targeted = computed(() => rows.value.some((r) => r.target));
</script>

<template>
  <table class="stays" data-test="stays-table">
    <caption class="sr-only">{{ t('board.stays.caption') }}</caption>
    <thead>
      <tr>
        <th scope="col">{{ t('board.stays.state') }}</th>
        <th scope="col">{{ t('board.stays.entries') }}</th>
        <th scope="col">{{ t('board.stays.median') }}</th>
        <th v-if="compared" scope="col">{{ t('board.stays.versus') }}</th>
        <th scope="col">{{ t('board.stays.p90') }}</th>
        <th scope="col">{{ t('board.stays.wait') }}</th>
        <template v-if="targeted">
          <th scope="col" class="stays__target">{{ t('board.stays.target') }}</th>
          <th scope="col">{{ t('board.stays.over') }}</th>
        </template>
      </tr>
    </thead>
    <tbody>
      <tr v-for="r in rows" :key="r.state" :data-empty="r.empty ? '' : undefined">
        <td class="stays__state">{{ r.label }}</td>
        <td :title="r.empty ? t('board.stays.noEntry') : undefined">{{ r.entries }}</td>
        <td class="stays__median">{{ r.median }}</td>
        <td v-if="compared"><span v-if="r.delta" class="stays__delta" :aria-label="r.delta.label || undefined">{{ r.delta.text }}</span><template v-else>—</template></td>
        <td><span class="stays__p90" :data-over="r.p90.over ? '' : undefined" :title="r.p90.title || undefined">{{ r.p90.text }}</span></td>
        <td :title="r.wait.title || undefined">{{ r.wait.text }}</td>
        <template v-if="r.target">
          <td class="stays__target">{{ r.target.text }}</td>
          <td :title="r.target.title || undefined"><span class="stays__over" :data-warn="r.target.warn ? '' : undefined">{{ r.target.over }}</span></td>
        </template>
        <td v-else-if="targeted" class="stays__target stays__none" colspan="2">{{ t('board.stats.noTarget') }}</td>
      </tr>
    </tbody>
  </table>
  <ul class="stay-cards" data-test="stays-cards">
    <li v-for="r in rows" :key="r.state" class="stay-card">
      <div class="stay-card__head">
        <span class="stay-card__state">{{ r.label }}</span>
        <span class="stay-card__median">{{ r.median }}</span>
        <span v-if="compared && r.delta" class="stays__delta" :aria-label="r.delta.label || undefined">{{ r.delta.text }}</span>
      </div>
      <dl class="stay-card__facts">
        <dt>{{ t('board.stays.p90') }}</dt><dd><span class="stays__p90" :data-over="r.p90.over ? '' : undefined" :title="r.p90.title || undefined">{{ r.p90.text }}</span></dd>
        <dt>{{ t('board.stays.wait') }}</dt><dd :title="r.wait.title || undefined">{{ r.wait.text }}</dd>
        <dt>{{ t('board.stays.entries') }}</dt><dd>{{ r.entries }}</dd>
        <template v-if="targeted">
          <dt>{{ t('board.stays.target') }}</dt>
          <dd v-if="r.target">{{ r.target.text }}</dd>
          <dd v-else class="stays__none">{{ t('board.stats.noTarget') }}</dd>
        </template>
        <template v-if="r.target">
          <dt>{{ t('board.stays.over') }}</dt><dd :title="r.target.title || undefined"><span class="stays__over" :data-warn="r.target.warn ? '' : undefined">{{ r.target.over }}</span></dd>
        </template>
      </dl>
    </li>
  </ul>
  <p v-if="!targeted" class="board-stays__note" data-test="stays-no-target">{{ t('board.stays.noTarget') }} <NuxtLink :to="boardTargetsPath(stays.board)" class="board-link">{{ t('board.stats.targets') }}</NuxtLink></p>
  <p v-if="!compared" class="board-stays__note" data-test="stays-no-compare">{{ t('board.stays.noCompare') }}</p>
</template>
