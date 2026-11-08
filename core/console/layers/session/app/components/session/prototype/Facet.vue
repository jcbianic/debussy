<script setup lang="ts">
// PROTOTYPE : une facette du rail : un titre, des valeurs à cocher avec leur nombre, « voir tout » au-delà de `limit`.
const props = defineProps<{ title: string; options: { id: string; count: number; label?: string; icon?: string }[]; limit?: number }>();
const model = defineModel<string[]>({ required: true });
const all = ref(false);
const shown = computed(() => (all.value || !props.limit ? props.options : props.options.slice(0, props.limit)));
const toggle = (id: string) => (model.value = model.value.includes(id) ? model.value.filter((v) => v !== id) : [...model.value, id]);
</script>

<template>
  <fieldset class="facet">
    <legend class="facet__title">{{ title }}<button v-if="model.length" type="button" class="facet__clear" @click="model = []">effacer</button></legend>
    <label v-for="o in shown" :key="o.id" class="facet__opt" :data-empty="!o.count || undefined">
      <input type="checkbox" :checked="model.includes(o.id)" @change="toggle(o.id)">
      <UIcon v-if="o.icon" :name="o.icon" class="facet__icon" />
      <span class="facet__label">{{ o.label ?? o.id }}</span>
      <span class="facet__count">{{ o.count }}</span>
    </label>
    <button v-if="limit && options.length > limit" type="button" class="facet__more" @click="all = !all">
      {{ all ? "moins" : `voir tout (${options.length})` }}
    </button>
  </fieldset>
</template>
