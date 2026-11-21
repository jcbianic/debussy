<script setup lang="ts">
// Orchestrator: the Raccourcis page (ADR 0031). Every command of the console, section by section, with the keys that act and a field
// for the instance's choice; « Enregistrer » (⌘S) writes it in debussy.toml, where it applies at once, without a restart. In its rail,
// a session of the instance asked to edit them (told the console's commands, which the layout gathers: useKeyboard), and how a shortcut
// is written. It alone reads and acts; the components present.
import { SHORTCUTS_COMMANDS } from "../../utils/instance";

definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance"), to: "/instance" }, { label: tk("instance.shortcuts") }], commands: SHORTCUTS_COMMANDS });
const { t } = useI18n();
const tongue = useTongue();
useHead({ title: () => t("instance.shortcuts") });
const { catalogue } = useKeyboard();
const s = useInstanceShortcuts();
const { shortcuts, saving, saveFailure, draft: ask, asking, askFailure } = s;
await s.ready;
onMounted(() => { void s.refresh(); });   // as it opens: a session of the instance may have edited the file

const chosen = computed(() => shortcuts.value?.chosen ?? {});
const draft = ref(instanceShortcutDraft(chosen.value));
watch(chosen, (c) => { draft.value = instanceShortcutDraft(c); });
const changed = computed(() => instanceShortcutsChanged(draft.value, chosen.value));
const sections = computed(() => catalogueSections(catalogue.value, tongue.value));
const save = () => s.save(instanceShortcutChoice(draft.value));
const reset = () => { draft.value = instanceShortcutDraft(chosen.value); };
useCommands(() => ({ "shortcuts.save": changed.value ? save : undefined }));
</script>

<template>
  <AppPage :rail-label="t('instance.shortcuts')">
    <template #title>{{ t("instance.shortcutsTitle") }}</template>
    <template #meta>
      <BaseMeta data-test="shortcuts-meta"><span>{{ instanceShortcutsSaid(shortcuts, tongue) }}</span><span class="mono">{{ SHORTCUTS_TABLE }}</span></BaseMeta>
    </template>
    <template #actions>
      <UButton :label="t('instance.cancel')" color="neutral" variant="outline" :disabled="!changed || saving" @click="reset" />
      <UButton icon="i-lucide-save" :label="t('instance.shortcut.save')" :disabled="!changed" :loading="saving" data-test="shortcuts-save" @click="save" />
    </template>
    <BaseNotice v-if="saveFailure" tone="bad" icon="i-lucide-circle-alert" data-test="shortcuts-error">{{ saveFailure }}</BaseNotice>
    <InstanceShortcutTable v-model:draft="draft" :sections="sections" :busy="saving" />
    <template #rail>
      <InstanceShortcutsRail v-model="ask" v-model:files="s.files.value" :busy="asking" :failure="askFailure" @ask="s.ask(instanceShortcutCommands(catalogue))" />
    </template>
  </AppPage>
</template>
