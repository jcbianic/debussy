<script setup lang="ts">
// A board's stays state by state (ADR 0078, D11), in the board's order: its entries and returns, the median and p90 of the net stay, the gap to the
// 30 days before, the Director's share of the wait, the target and the entries over it. A table; under 640 px a card per state, from the same rows, so
// nothing scrolls sideways and an overshoot stays in view. The brick computed the figures (`boardStayRows` words them). Presenter.
import type { BoardStays } from "../../utils/boardStats";

const props = defineProps<{ stays: BoardStays }>();
const { t } = useI18n();
const tongue = useTongue();
const rows = computed(() => boardStayRows(props.stays, tongue.value));
</script>

<template>
  <table class="stays" data-test="stays-table">
    <caption class="sr-only">{{ t('board.stays.caption') }}</caption>
    <thead>
      <tr>
        <th scope="col">{{ t('board.stays.state') }}</th>
        <th scope="col">{{ t('board.stays.entries') }}</th>
        <th scope="col">{{ t('board.stays.median') }}</th>
        <th scope="col">{{ t('board.stays.versus') }}</th>
        <th scope="col">{{ t('board.stays.p90') }}</th>
        <th scope="col">{{ t('board.stays.wait') }}</th>
        <th scope="col" class="stays__target">{{ t('board.stays.target') }}</th>
        <th scope="col">{{ t('board.stays.over') }}</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="r in rows" :key="r.state" :data-empty="r.empty ? '' : undefined">
        <td class="stays__state">{{ r.label }}</td>
        <td :title="r.empty ? t('board.stays.noEntry') : undefined">{{ r.entries }}</td>
        <td class="stays__median">{{ r.median }}</td>
        <td><span v-if="r.delta" class="stays__delta" :data-tone="r.delta.tone" :aria-label="r.delta.label || undefined">{{ r.delta.text }}</span><template v-else>—</template></td>
        <td><span class="stays__p90" :data-over="r.p90.over ? '' : undefined" :title="r.p90.title || undefined">{{ r.p90.text }}</span></td>
        <td :title="r.wait.title || undefined">{{ r.wait.text }}</td>
        <template v-if="r.target">
          <td class="stays__target">{{ r.target.text }}</td>
          <td :title="r.target.title || undefined"><span class="stays__over" :data-warn="r.target.warn ? '' : undefined">{{ r.target.over }}</span></td>
        </template>
        <td v-else class="stays__target stays__none" colspan="2">{{ t('board.stats.noTarget') }}</td>
      </tr>
    </tbody>
  </table>
  <ul class="stay-cards" data-test="stays-cards">
    <li v-for="r in rows" :key="r.state" class="stay-card">
      <div class="stay-card__head">
        <span class="stay-card__state">{{ r.label }}</span>
        <span class="stay-card__median">{{ r.median }}</span>
        <span v-if="r.delta" class="stays__delta" :data-tone="r.delta.tone" :aria-label="r.delta.label || undefined">{{ r.delta.text }}</span>
      </div>
      <dl class="stay-card__facts">
        <dt>{{ t('board.stays.p90') }}</dt><dd><span class="stays__p90" :data-over="r.p90.over ? '' : undefined" :title="r.p90.title || undefined">{{ r.p90.text }}</span></dd>
        <dt>{{ t('board.stays.wait') }}</dt><dd :title="r.wait.title || undefined">{{ r.wait.text }}</dd>
        <dt>{{ t('board.stays.entries') }}</dt><dd>{{ r.entries }}</dd>
        <dt>{{ t('board.stays.target') }}</dt>
        <dd v-if="r.target">{{ r.target.text }}</dd>
        <dd v-else class="stays__none">{{ t('board.stats.noTarget') }}</dd>
        <template v-if="r.target">
          <dt>{{ t('board.stays.over') }}</dt><dd :title="r.target.title || undefined"><span class="stays__over" :data-warn="r.target.warn ? '' : undefined">{{ r.target.over }}</span></dd>
        </template>
      </dl>
    </li>
  </ul>
</template>
