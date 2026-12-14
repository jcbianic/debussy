<script setup lang="ts">
// « À toi »: what waits for the Director, at the head of the card's column, in the order of priority (`cardForYou`), numbered. An entry opens its view when clicked and stays in its place,
// ticked and said « ouverte », « lue », « répondu » or « tranché » in the line its why was in (so its height never changes); it leaves the list only at « Ranger les traitées »,
// or at the next load of the card.
import type { CardForYouEntry } from "../../utils/cardForYou";

const props = defineProps<{ items: readonly CardForYouEntry[]; active: string }>();
const emit = defineEmits<{ open: [tab: string]; tidy: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const waiting = computed(() => props.items.filter((i) => !i.done).length);
const dealt = computed(() => props.items.length - waiting.value);
</script>

<template>
  <section v-if="items.length" class="card-foryou" :aria-label="t('card.forYou.label')" data-test="card-foryou">
    <p class="card-foryou__head" data-test="card-foryou-head">
      {{ t("card.forYou.label") }}<b class="num">{{ waiting || t("card.forYou.none") }}</b>
      <button v-if="dealt" type="button" class="card-foryou__tidy" data-test="card-foryou-tidy" @click="emit('tidy')">{{ t("card.forYou.tidy", dealt) }}</button>
    </p>
    <ol class="card-foryou__list">
      <li v-for="(i, n) in items" :key="i.key">
        <button type="button" class="card-foryou__item" :data-kind="i.kind" :data-done="i.done || undefined" :aria-current="active === i.tab" :data-tab="i.tab" data-test="card-foryou-item" @click="emit('open', i.tab)">
          <span class="card-foryou__rank num"><UIcon v-if="i.done" name="i-lucide-check" /><template v-else>{{ n + 1 }}</template></span>
          <b>{{ i.label }}</b>
          <small>{{ i.done ? cardForYouDone(i, active, tongue) : i.sub }}</small>
        </button>
      </li>
    </ol>
  </section>
</template>
