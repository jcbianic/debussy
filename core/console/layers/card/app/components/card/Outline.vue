<script setup lang="ts">
// The section being read is the last whose heading reached the top of the frame the text scrolls in (`cardTextTop`: the page's `scroll-padding-top` when the document scrolls), the first while none has, the last when the end of the document is on screen.
// Watched with IntersectionObserver, as AppPage does, no scroll listener; without an observer (a test's DOM) nothing is marked.
import type { MdOutlineEntry } from "../../../../../app/utils/markdown";
import { cardTextTop } from "../../utils/cardMarginNotes.ts";

const { t } = useI18n();
const props = defineProps<{ entries: MdOutlineEntry[]; counts?: Readonly<Record<string, number>> }>();
const said = (e: MdOutlineEntry) => (props.counts?.[e.id] ? `${e.text}, ${t("card.versions.pending", { n: props.counts[e.id] })}` : undefined);
const route = useRoute();
const ids = computed(() => props.entries.flatMap((e) => [e.id, ...e.under.map((u) => u.id)]));
const targets = () => ids.value.map((id) => document.getElementById(id)).filter((el): el is HTMLElement => !!el);
const reading = useReading(targets, { line: () => cardTextTop(targets()[0]!), end: () => document.querySelector(".card-artifact > .md")?.lastElementChild });
const live = ref(false);
onMounted(() => { live.value = typeof IntersectionObserver !== "undefined"; });
const current = computed(() => (live.value ? ids.value[reading.value.at] ?? "" : ""));
</script>

<template>
  <nav class="card-outline" :aria-label="t('card.outline.label')" data-test="outline">
    <ul>
      <li v-for="e in entries" :key="e.id">
        <NuxtLink :to="{ query: route.query, hash: '#' + e.id }" replace :title="e.text" :aria-label="said(e)" :data-pending="counts?.[e.id] ? '' : undefined" :aria-current="current === e.id ? 'location' : undefined">{{ e.text }}</NuxtLink>
        <span v-if="counts?.[e.id]" class="card-outline__pending" aria-hidden="true">{{ counts[e.id] }}</span>
        <ul v-if="e.under.length">
          <li v-for="u in e.under" :key="u.id">
            <NuxtLink :to="{ query: route.query, hash: '#' + u.id }" replace :title="u.text" :aria-label="said(u)" :data-pending="counts?.[u.id] ? '' : undefined" :aria-current="current === u.id ? 'location' : undefined">{{ u.text }}</NuxtLink>
            <span v-if="counts?.[u.id]" class="card-outline__pending" aria-hidden="true">{{ counts[u.id] }}</span>
          </li>
        </ul>
      </li>
    </ul>
  </nav>
</template>
