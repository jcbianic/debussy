<script setup lang="ts">
// A command of `<InstanceShortcutTable>`, a component of its own: what is typed in one field draws that row alone, and a slice of the table its rows (utils/fromTop.ts).
defineProps<{ command: CatalogueRow; text: string; busy?: boolean }>();
defineEmits<{ set: [id: string, text: string]; copy: [id: string] }>();
const { t } = useI18n();
</script>

<template>
  <li class="shortcuts__row" :data-test="`shortcut-${command.id}`">
    <span class="shortcuts__what">
      <UIcon v-if="command.icon" :name="command.icon" class="icon-s" />
      <b>{{ command.label }}</b>
      <BaseCopyId :id="command.id" @copy="$emit('copy', $event)" />
      <small v-if="command.pages" class="shortcuts__pages" data-test="shortcut-pages">{{ command.pages }}</small>
      <small v-if="command.differs" class="shortcuts__pages" data-test="shortcut-differs">{{ command.differs }}</small>
    </span>
    <span class="shortcuts__keys" data-test="shortcut-keys">
      <span v-for="k in command.keys" :key="k" class="shortcuts__key"><UKbd v-for="(x, i) in kbds(k)" :key="i" :value="x" /></span>
      <span v-if="!command.keys.length" class="shortcuts__none">{{ t("instance.shortcut.none") }}</span>
      <BasePill v-if="command.chosen" tone="active" outline>{{ t("instance.shortcut.instance") }}</BasePill>
    </span>
    <UInput :model-value="text" size="sm" class="shortcuts__field" :placeholder="command.own.join(', ') || SHORTCUT_NONE" :disabled="busy"
            :aria-label="t('instance.shortcut.aria', { label: command.label })" :data-test="`shortcut-field-${command.id}`" @update:model-value="$emit('set', command.id, String($event))" />
    <span class="shortcuts__acts">
      <UButton icon="i-lucide-ban" size="xs" color="neutral" variant="ghost" :aria-label="t('instance.shortcut.noneAria', { label: command.label })" :title="t('instance.shortcut.noneTitle')"
               :disabled="busy" :data-test="`shortcut-none-${command.id}`" @click="$emit('set', command.id, SHORTCUT_NONE)" />
      <UButton icon="i-lucide-rotate-ccw" size="xs" color="neutral" variant="ghost" :aria-label="t('instance.shortcut.ownAria', { label: command.label })"
               :title="t('instance.shortcut.ownTitle')" :disabled="busy" :data-test="`shortcut-own-${command.id}`" @click="$emit('set', command.id, '')" />
    </span>
  </li>
</template>
