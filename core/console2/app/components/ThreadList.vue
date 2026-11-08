<script setup lang="ts">
import { inScope } from "~/composables/useChatDock";
// `scope` : seulement les fils dont l'identifiant commence ainsi (ceux d'un board) ; absent, tous.
const props = defineProps<{ activeId?: string | null; scope?: string | null }>();
const emit = defineEmits<{ select: [id: string] }>();
const { vThreads: threads } = useConsole();
const sorted = computed(() => inScope(threads.value, props.scope ?? null).sort((a, b) => (a.state === "waiting-you" ? -1 : 0) - (b.state === "waiting-you" ? -1 : 0) || a.lastMin - b.lastMin));
const kind = { card: "Carte", session: "Session", direct: "Direct" } as const;
</script>

<template>
  <ul class="tl" role="list" aria-label="Conversations">
    <li v-for="t in sorted" :key="t.id">
      <button type="button" class="item" :aria-current="activeId === t.id ? 'true' : undefined" @click="emit('select', t.id)">
        <span class="led" :data-state="t.state" />
        <span class="txt">
          <b>{{ t.title }}</b>
          <small>{{ kind[t.kind] }} · {{ t.agent }} · {{ ago(t.lastMin) }}</small>
        </span>
        <span v-if="t.unread" class="n num">{{ t.unread }}</span>
      </button>
    </li>
  </ul>
</template>

<style scoped>
.tl { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
.item { width: 100%; display: flex; align-items: center; gap: 10px; padding: 9px 10px; border: 0; border-radius: var(--sk-radius); background: none; color: inherit; text-align: left; font: inherit; cursor: pointer; }
.item:hover { background: var(--sk-sunk); }
.item[aria-current] { background: var(--sk-sunk); box-shadow: inset 0 0 0 1px var(--sk-line2); }
.led { flex: none; width: 8px; height: 8px; border-radius: 99px; background: var(--sk-line2); }
.led[data-state="waiting-you"] { background: var(--sk-human); box-shadow: 0 0 0 3px color-mix(in oklab, var(--sk-human) 25%, transparent); }
.led[data-state="active"] { background: var(--sk-ok); }
.txt { display: flex; flex-direction: column; min-width: 0; line-height: 1.3; }
.txt b { font-size: 13.5px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.txt small { font-size: 11.5px; color: var(--sk-ink3); }
.n { margin-left: auto; min-width: 18px; padding: 0 5px; text-align: center; border-radius: 99px; background: var(--sk-accent); color: var(--sk-on-accent); font: 600 11px/18px var(--sk-font-mono); }
</style>
