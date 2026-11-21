<script setup lang="ts">
// The console's commands, section by section (where to go, the console's gestures, then each page's), each with the keys that act now
// (the instance's marked) and a field for the instance's choice: its shortcuts separated by commas, « aucun » for none, empty for the
// command's own keys, which the field shows while it is empty. A presenter: the fields are its `draft` (v-model), by command id.
defineProps<{ sections: readonly { title: string; entries: readonly CatalogueEntry[] }[]; busy?: boolean }>();
const draft = defineModel<Record<string, string>>("draft", { required: true });
const { t } = useI18n();
const set = (id: string, text: string) => { draft.value = { ...draft.value, [id]: text }; };
</script>

<template>
  <div class="shortcuts" data-test="shortcuts">
    <section v-for="s in sections" :key="s.title" class="shortcuts__section">
      <h2 class="shortcuts__title">{{ s.title }}</h2>
      <ul class="shortcuts__list">
        <li v-for="e in s.entries" :key="e.id" class="shortcuts__row" :data-test="`shortcut-${e.id}`">
          <span class="shortcuts__what">
            <UIcon v-if="e.icon" :name="e.icon" class="icon-s" />
            <b>{{ e.label }}</b>
            <span class="mono shortcuts__id">{{ e.id }}</span>
          </span>
          <span class="shortcuts__keys" data-test="shortcut-keys">
            <span v-for="k in e.keys" :key="k" class="shortcuts__key"><UKbd v-for="(x, i) in kbds(k)" :key="i" :value="x" /></span>
            <span v-if="!e.keys.length" class="shortcuts__none">{{ t("instance.shortcut.none") }}</span>
            <BasePill v-if="e.chosen" tone="active" outline>{{ t("instance.shortcut.instance") }}</BasePill>
          </span>
          <UInput :model-value="draft[e.id] ?? ''" size="sm" class="shortcuts__field" :placeholder="e.own.join(', ') || SHORTCUT_NONE" :disabled="busy"
                  :aria-label="t('instance.shortcut.aria', { label: e.label })" :data-test="`shortcut-field-${e.id}`" @update:model-value="set(e.id, String($event))" />
          <span class="shortcuts__acts">
            <UButton icon="i-lucide-ban" size="xs" color="neutral" variant="ghost" :aria-label="t('instance.shortcut.noneAria', { label: e.label })" :title="t('instance.shortcut.noneTitle')"
                     :disabled="busy" :data-test="`shortcut-none-${e.id}`" @click="set(e.id, SHORTCUT_NONE)" />
            <UButton icon="i-lucide-rotate-ccw" size="xs" color="neutral" variant="ghost" :aria-label="t('instance.shortcut.ownAria', { label: e.label })"
                     :title="t('instance.shortcut.ownTitle')" :disabled="busy" :data-test="`shortcut-own-${e.id}`" @click="set(e.id, '')" />
          </span>
        </li>
      </ul>
    </section>
  </div>
</template>
