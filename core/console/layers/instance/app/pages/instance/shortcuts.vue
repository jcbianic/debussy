<script setup lang="ts">
import { SHORTCUTS_COMMANDS } from "../../utils/instance";

definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance"), to: "/instance" }, { label: tk("instance.shortcuts") }], commands: SHORTCUTS_COMMANDS, reads: () => [instanceReads().shortcuts()] });
const { t } = useI18n();
const tongue = useTongue();
useHead({ title: () => t("instance.shortcuts") });
const { catalogue } = useKeyboard();
const { copy } = useNotify();
const s = useInstanceShortcuts();
const { shortcuts, saving, saveFailure, draft: ask, asking, askFailure } = s;
await s.ready;
onMounted(() => { void s.refresh(); });

const chosen = computed(() => shortcuts.value?.chosen ?? {});
const draft = ref(instanceShortcutDraft(chosen.value));
watch(chosen, (now, was) => { draft.value = instanceShortcutKept(draft.value, was, now); });
const changed = computed(() => instanceShortcutsChanged(draft.value, chosen.value));
const sections = computed<ReturnType<typeof catalogueSections>>((before) => keepSame(before, catalogueSections(catalogue.value, tongue.value)));   // read again as the page opens: the same commands draw nothing again
const reset = () => { draft.value = instanceShortcutDraft(chosen.value); };
const save = async () => { if (await s.save(instanceShortcutChoice(draft.value))) reset(); };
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
      <span v-if="!changed" class="shortcuts__none" data-test="shortcuts-unchanged">{{ t("instance.shortcut.unchanged") }}</span>
      <UButton icon="i-lucide-save" :variant="changed ? 'solid' : 'outline'" :label="t('instance.shortcut.save')" :disabled="!changed" :loading="saving" data-test="shortcuts-save" @click="save" />
    </template>
    <BaseNotice v-if="saveFailure" tone="bad" icon="i-lucide-circle-alert" data-test="shortcuts-error">{{ saveFailure }}</BaseNotice>
    <InstanceShortcutTable v-model:draft="draft" :sections="sections" :busy="saving" @copy="copy" />
    <template #rail>
      <InstanceShortcutsRail v-model="ask" v-model:files="s.files.value" :busy="asking" :failure="askFailure" @ask="s.ask(instanceShortcutCommands(catalogue))" />
    </template>
  </AppPage>
</template>
