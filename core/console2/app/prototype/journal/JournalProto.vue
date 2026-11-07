<script setup lang="ts">
// PROTOTYPE JETABLE (2026-11-03-d3, étape 1) : trois variantes du Journal d'une carte sur la vraie fiche, onglet Journal, ?variant=A|B|C
// (sans ?variant=, le Journal actuel). Le filtre Tout / Toi seulement est commun ; ?qui=toi l'ouvre filtré (pour les captures).
import type { CardDetail } from "~/data/types";
import { byDay, protoEvents } from "./model";
import VariantA from "./VariantA.vue";
import VariantB from "./VariantB.vue";
import VariantC from "./VariantC.vue";
import PrototypeSwitcher from "../PrototypeSwitcher.vue";

const props = defineProps<{ detail: CardDetail; variant: string }>();
const route = useRoute();
const VARIANTS = [{ key: "A", name: "Fil par jour" }, { key: "B", name: "Deux voies" }, { key: "C", name: "Registre" }];
const only = ref(route.query.qui === "toi");
const nowMs = Date.now();
const all = computed(() => protoEvents(props.detail, nowMs));
const mine = computed(() => all.value.filter((e) => e.actor === "director"));
const days = computed(() => byDay(only.value ? mine.value : all.value, nowMs));
</script>

<template>
  <div class="jp">
    <div class="bar">
      <div class="seg" role="radiogroup" aria-label="Filtre du journal">
        <button role="radio" :aria-checked="!only" @click="only = false">Tout <span>{{ all.length }}</span></button>
        <button role="radio" :aria-checked="only" @click="only = true">Toi seulement <span>{{ mine.length }}</span></button>
      </div>
      <p class="tag">Prototype · variante {{ variant }}</p>
    </div>
    <VariantA v-if="variant === 'A'" :days="days" :only="only" />
    <VariantB v-else-if="variant === 'B'" :days="days" :only="only" />
    <VariantC v-else :days="days" :only="only" />
    <PrototypeSwitcher :variants="VARIANTS" :current="variant" />
  </div>
</template>

<style scoped>
.jp { display: flex; flex-direction: column; gap: 14px; padding-bottom: 72px; }
.bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.seg { display: inline-flex; border: 1px solid var(--sk-line2); border-radius: 99px; padding: 2px; }
.seg button { padding: 4px 12px; border-radius: 99px; font-size: 13px; color: var(--sk-ink2); background: none; border: 0; cursor: pointer; min-height: 32px; }
.seg button[aria-checked="true"] { background: var(--sk-ink); color: var(--sk-ground); }
.seg span { margin-left: 4px; opacity: .7; font-variant-numeric: tabular-nums; }
.tag { margin: 0; font-size: 11.5px; color: var(--sk-ink3); border: 1px dashed var(--sk-line2); border-radius: 6px; padding: 2px 8px; }
</style>
