<script setup lang="ts">
const props = defineProps<{ sections: readonly { title: string; entries: readonly CatalogueRow[] }[]; busy?: boolean }>();
defineEmits<{ copy: [id: string] }>();
const draft = defineModel<Record<string, string>>("draft", { required: true });
const set = (id: string, text: string) => { draft.value = { ...draft.value, [id]: text }; };
const drawn = fromTop(() => props.sections.reduce((n, s) => n + s.entries.length, 0), { first: 30, step: 10 });
const shown = computed(() => firstRows(props.sections, "entries", drawn.value));
</script>

<template>
  <div class="shortcuts" data-test="shortcuts">
    <section v-for="s in shown" :key="s.title" class="shortcuts__section">
      <h2 class="shortcuts__title">{{ s.title }}</h2>
      <ul class="shortcuts__list">
        <InstanceShortcutRow v-for="e in s.entries" :key="e.id" :command="e" :text="draft[e.id] ?? ''" :busy="busy" @set="set" @copy="$emit('copy', $event)" />
      </ul>
    </section>
  </div>
</template>
