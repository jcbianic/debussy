<script setup lang="ts">
// The picture of a dag on a narrow screen, neutral like `CardDagMap`: the strip of marks, then the boxes by level (« Niveau n · d'abord »), a line
// each, full width, that says in plain words what the box needs (« après : Périmètre, Données »). Each line is a button of 44 px at least.
import type { CardDagBoxView } from "../../utils/dag";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ boxes: readonly CardDagBoxView[]; last?: string }>();
const emit = defineEmits<{ open: [id: string] }>();
const levels = computed(() => cardDagLevels(props.boxes));
const icon = (state: string) => (state === "done" ? "i-lucide-check" : state === "blocked" ? "i-lucide-lock" : state === "reopened" ? "i-lucide-rotate-ccw" : "");
</script>

<template>
  <div class="card-dag__list" data-test="card-dag-list">
    <CardDagFrise :boxes="boxes" :current="last" />
    <section v-for="(ids, l) in levels" :key="l" class="card-dag__level" :data-test="`card-dag-level-${l}`">
      <h3>{{ l === 0 ? t("card.dag.levelFirst", { n: l + 1 }) : t("card.dag.levelN", { n: l + 1 }) }}</h3>
      <ul>
        <li v-for="b in ids" :key="b.id">
          <button
            type="button" class="card-dag__row" :data-state="b.state" :data-last="b.id === last || undefined" :data-live="b.live || undefined"
            :aria-label="t('card.dag.boxAria', { label: b.label, state: tongue.label(CARD_DAG_STATES[b.state]!), flags: '', sub: b.sub })" :data-test="`card-dag-row-${b.id}`" @click="emit('open', b.id)"
          >
            <span class="card-dag__top"><UIcon v-if="icon(b.state)" :name="icon(b.state)" class="icon-s" />{{ tongue.label(CARD_DAG_STATES[b.state]!) }}<CardDagFlags :box="b" /></span>
            <span class="card-dag__label">{{ b.label }}</span>
            <span v-if="b.bar.length" class="card-dag__bar" aria-hidden="true"><i v-for="(on, i) in b.bar" :key="i" :data-on="on || undefined" /></span>
            <span class="card-dag__sub" :data-live="b.live || undefined">{{ b.sub }}</span>
          </button>
        </li>
      </ul>
    </section>
  </div>
</template>
