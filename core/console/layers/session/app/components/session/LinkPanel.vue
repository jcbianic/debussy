<script setup lang="ts">
// A link's panel: everything the pair said to each other, word for word. ◀ ▶ go from one pair to the next; the chosen message is
// highlighted and brought into view; an item's brief (what a start put first) is drawn apart; the page's own buttons go under the header (`actions`). On a narrow screen the panel is a bottom sheet: × closes it (the page opens it and listens to it).
import type { PairView } from "../../utils/sessionTree";

const props = defineProps<{ view: PairView; item: string | null }>();
const emit = defineEmits<{ step: [by: number]; close: [] }>();

const list = ref<HTMLElement | null>(null);
function reveal() {
  if (!props.item) return;
  for (const el of list.value?.querySelectorAll<HTMLElement>("[data-item]") ?? []) if (el.dataset.item === props.item) el.scrollIntoView({ block: "nearest" });
}
watch(() => [props.item, props.view.index], () => nextTick(reveal), { flush: "post" });
onMounted(reveal);
</script>

<template>
  <aside class="linkpanel" data-test="link-panel" :aria-label="$t('session.linkPanel.label')">
    <header class="linkpanel__head">
      <button class="linkpanel__nav" type="button" :aria-label="$t('session.linkPanel.previous')" data-test="prev" @click="emit('step', -1)">◀</button>
      <div class="linkpanel__title">
        <b data-test="link-title">{{ view.title }}</b>
        <span>{{ view.summary }} · {{ view.index + 1 }}/{{ view.total }}</span>
      </div>
      <button class="linkpanel__nav" type="button" :aria-label="$t('session.linkPanel.next')" data-test="next" @click="emit('step', 1)">▶</button>
      <button class="linkpanel__close" type="button" :aria-label="$t('session.close')" data-test="close" @click="emit('close')">×</button>
    </header>
    <div v-if="$slots.actions" class="linkpanel__acts" data-test="link-actions"><slot name="actions" /></div>
    <ol ref="list" class="linkpanel__items">
      <li v-for="i in view.items" :key="i.id" class="linkpanel__item" :data-hue="i.hue" :data-kind="i.kind" :data-item="i.id"
          :data-selected="i.id === item || undefined" data-test="link-item">
        <div class="linkpanel__meta">
          <span>{{ i.dir }}</span><span>{{ i.time }}</span><span>{{ i.route }}</span>
          <span v-if="i.wait" class="linkpanel__wait" :data-pending="i.pending || undefined">{{ i.wait }}</span>
        </div>
        <div v-if="i.brief" class="linkpanel__brief" data-test="link-brief"><b>{{ i.brief.label }}</b>{{ i.brief.text }}</div>
        <div v-if="i.body" class="linkpanel__body" data-test="link-body">{{ i.body }}</div>
      </li>
    </ol>
  </aside>
</template>
