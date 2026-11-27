<script setup lang="ts">
// The outline of a markdown document (its sections, two levels), in the rail of its page: each entry leads to its section, in place and
// keeping the query; the section being read is marked (`aria-current`). It is the last section whose heading reached the line under the
// page's header (where a jump puts it: the page's `scroll-padding-top`), the first while none has, and the last one when the end of the
// document is on screen. Watched with IntersectionObserver, as AppPage does, and no scroll listener: the headings by a one-pixel band
// on that line, the end of the document by the window (`useReading`). Without an observer (a test's DOM) nothing is marked.
import type { MdOutlineEntry } from "../../../../../app/utils/markdown";

const { t } = useI18n();
const props = defineProps<{ entries: MdOutlineEntry[] }>();
const route = useRoute();
const ids = computed(() => props.entries.flatMap((e) => [e.id, ...e.under.map((u) => u.id)]));
const targets = () => ids.value.map((id) => document.getElementById(id)).filter((el): el is HTMLElement => !!el);
const reading = useReading(targets, { end: () => document.querySelector(".card-artifact > .md")?.lastElementChild });
const live = ref(false);   // an observer is there: only then is a section marked
onMounted(() => { live.value = typeof IntersectionObserver !== "undefined"; });
const current = computed(() => (live.value ? ids.value[reading.value.at] ?? "" : ""));
</script>

<template>
  <nav class="card-outline" :aria-label="t('card.outline.label')" data-test="outline">
    <ul>
      <li v-for="e in entries" :key="e.id">
        <NuxtLink :to="{ query: route.query, hash: '#' + e.id }" replace :title="e.text" :aria-current="current === e.id ? 'location' : undefined">{{ e.text }}</NuxtLink>
        <ul v-if="e.under.length">
          <li v-for="u in e.under" :key="u.id">
            <NuxtLink :to="{ query: route.query, hash: '#' + u.id }" replace :title="u.text" :aria-current="current === u.id ? 'location' : undefined">{{ u.text }}</NuxtLink>
          </li>
        </ul>
      </li>
    </ul>
  </nav>
</template>
