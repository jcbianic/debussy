<script setup lang="ts">
// La navigation par runs, qui reste simple quel que soit le volume. Jusqu'à FLAT_MAX runs : une bande de segments (numéro, durée, coût).
// Au-delà : une barre de taille fixe : précédent / suivant, le run courant (« run 14 / 20 ») qui ouvre la liste de tous les runs, et une
// frise d'un trait par run. Un clic sur un run émet `jump`.
import type { ChatRun } from "../../utils/chat";

const props = defineProps<{ runs: ChatRun[]; current: number; now: number }>();
const emit = defineEmits<{ jump: [n: number] }>();
const compact = computed(() => isCompact(props.runs.length));
const open = ref(false);
const root = ref<HTMLElement>();
const list = ref<HTMLElement>();
const asked = (r: ChatRun) => r.asked[0]?.body ?? "";
const price = (r: ChatRun) => (r.cost === null ? "en cours" : usd(r.cost));
const step = (d: number) => emit("jump", Math.min(props.runs.length, Math.max(1, props.current + d)));
const pick = (n: number) => { open.value = false; emit("jump", n); };
function outside(e: MouseEvent) { if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false; }
watch(open, (o) => { if (o) void nextTick(() => list.value?.querySelector<HTMLElement>("[aria-current]")?.scrollIntoView({ block: "center" })); });
onMounted(() => { document.addEventListener("click", outside); onBeforeUnmount(() => document.removeEventListener("click", outside)); });
</script>

<template>
  <div v-if="runs.length" ref="root" class="runnav" data-test="runnav" @keydown.esc="open = false">
    <ol v-if="!compact" class="runnav__strip" aria-label="Runs">
      <li v-for="r in runs" :key="r.id">
        <button type="button" :aria-current="current === r.n ? 'true' : undefined" :data-live="r.live || undefined" @click="emit('jump', r.n)">
          <b>run {{ r.n }}</b><small class="num">{{ duration(r.start, r.end, now) }} · {{ price(r) }}</small>
        </button>
      </li>
    </ol>
    <template v-else>
      <div class="runnav__bar">
        <button type="button" class="runnav__step" aria-label="Run précédent" :disabled="current <= 1" @click="step(-1)"><UIcon name="i-lucide-chevron-left" class="icon-m" /></button>
        <button type="button" class="runnav__now" aria-haspopup="listbox" :aria-expanded="open" @click="open = !open">
          <b>run {{ current }}</b><span class="num">/ {{ runs.length }}</span><UIcon name="i-lucide-chevrons-up-down" class="icon-s" />
        </button>
        <button type="button" class="runnav__step" aria-label="Run suivant" :disabled="current >= runs.length" @click="step(1)"><UIcon name="i-lucide-chevron-right" class="icon-m" /></button>
        <ol class="runnav__ticks" aria-label="Frise des runs">
          <li v-for="r in runs" :key="r.id">
            <button type="button" :aria-current="current === r.n ? 'true' : undefined" :data-live="r.live || undefined" :title="`run ${r.n} · ${duration(r.start, r.end, now)} · ${price(r)}`" @click="emit('jump', r.n)"><i /></button>
          </li>
        </ol>
      </div>
      <div v-if="open" ref="list" class="runnav__list" role="listbox" aria-label="Tous les runs">
        <button v-for="r in [...runs].reverse()" :key="r.id" type="button" role="option" :aria-selected="current === r.n" :aria-current="current === r.n ? 'true' : undefined" @click="pick(r.n)">
          <b class="num">{{ r.n }}</b><span class="runnav__ask">{{ asked(r) }}</span><small class="num">{{ duration(r.start, r.end, now) }} · {{ price(r) }}</small>
        </button>
      </div>
    </template>
  </div>
</template>
