<script setup lang="ts">
// Le panneau d'un lien : tout ce que la paire s'est dit, mot pour mot. ◀ ▶ passent d'une paire à l'autre ; le message choisi est mis en
// évidence et amené en vue. Sur un écran étroit le panneau est une feuille du bas : × la ferme (la page l'ouvre et l'écoute).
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
  <aside class="linkpanel" data-test="link-panel" aria-label="Le lien choisi">
    <header class="linkpanel__head">
      <button class="linkpanel__nav" type="button" aria-label="Lien précédent" data-test="prev" @click="emit('step', -1)">◀</button>
      <div class="linkpanel__title">
        <b data-test="link-title">{{ view.title }}</b>
        <span>{{ view.summary }} · {{ view.index + 1 }}/{{ view.total }}</span>
      </div>
      <button class="linkpanel__nav" type="button" aria-label="Lien suivant" data-test="next" @click="emit('step', 1)">▶</button>
      <button class="linkpanel__close" type="button" aria-label="Fermer" data-test="close" @click="emit('close')">×</button>
    </header>
    <ol ref="list" class="linkpanel__items">
      <li v-for="i in view.items" :key="i.id" class="linkpanel__item" :data-role="i.role" :data-kind="i.kind" :data-item="i.id"
          :data-selected="i.id === item || undefined" data-test="link-item">
        <div class="linkpanel__meta">
          <span>{{ i.dir }}</span><span>{{ i.time }}</span><span>{{ i.route }}</span>
          <span v-if="i.wait" class="linkpanel__wait" :data-pending="i.pending || undefined">{{ i.wait }}</span>
        </div>
        <div class="linkpanel__body" data-test="link-body">{{ i.body }}</div>
      </li>
    </ol>
  </aside>
</template>
