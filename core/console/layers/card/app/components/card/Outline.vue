<script setup lang="ts">
// The outline of a markdown document (its sections, two levels), in the rail of its page: each entry leads to its section, in place and
// keeping the query; the section being read is marked (`aria-current`). It is the last section whose heading reached the line under the
// page's header (where a jump puts it: the page's `scroll-padding-top`), the first while none has, and the last one when the end of the
// document is on screen. Watched with IntersectionObserver, as AppPage does, and no scroll listener: the headings by a one-pixel band
// on that line, the end of the document by the window. Without an observer (a test's DOM) nothing is marked.
import type { MdOutlineEntry } from "../../../../../app/utils/markdown";

const { t } = useI18n();
const props = defineProps<{ entries: MdOutlineEntry[] }>();
const route = useRoute();
const ids = computed(() => props.entries.flatMap((e) => [e.id, ...e.under.map((u) => u.id)]));
const current = ref("");
const observers: IntersectionObserver[] = [];
const stop = () => observers.splice(0).forEach((o) => o.disconnect());
function follow() {
  stop();
  if (typeof IntersectionObserver === "undefined" || !ids.value.length) return;
  const line = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
  const reached = new Set<string>();
  let end = false;
  const settle = () => { current.value = end ? ids.value.at(-1)! : ([...ids.value].reverse().find((id) => reached.has(id)) ?? ids.value[0]!); };
  settle();
  const headings = new IntersectionObserver((seen) => {
    for (const e of seen) {
      if (e.isIntersecting || e.boundingClientRect.top < line + 1) reached.add(e.target.id);
      else reached.delete(e.target.id);
    }
    settle();
  }, { rootMargin: `-${line + 1}px 0px -${Math.max(0, window.innerHeight - line - 2)}px 0px` });
  const last = document.querySelector(".card-artifact > .md")?.lastElementChild;
  observers.push(headings);
  for (const id of ids.value) { const el = document.getElementById(id); if (el) headings.observe(el); }
  if (!last) return;
  const ending = new IntersectionObserver(([e]) => { end = !!e?.isIntersecting; settle(); });
  observers.push(ending);
  ending.observe(last);
}
onMounted(follow);
watch(ids, () => nextTick(follow));
onBeforeUnmount(stop);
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
