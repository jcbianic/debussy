<script setup lang="ts">
// The Raccourcis page's rail: ask a session of the instance to edit them (it is told their grammar and every command of the console with
// its keys, then what the Director writes; its page opens), and how a shortcut is written, to write one by hand.
defineProps<{ busy: boolean; failure: string }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ ask: [] }>();
const { t } = useI18n();
</script>

<template>
  <BaseFold name="instance-shortcuts-ask" :title="t('instance.shortcut.askTitle')" icon="i-lucide-bot">
    <i18n-t keypath="instance.shortcut.askText" tag="p" class="instance-panel__text"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t>
    <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" :label="t('instance.shortcut.open')"
                  :placeholder="t('instance.shortcut.placeholder')"
                  :aria-label="t('instance.shortcut.askAria')" optional data-test="shortcuts-ask" @submit="$emit('ask')" />
  </BaseFold>
  <BaseFold name="instance-shortcuts-write" :title="t('instance.shortcut.writeTitle')" icon="i-lucide-keyboard">
    <dl class="facts" data-test="shortcuts-grammar">
      <dt>{{ t("instance.shortcut.one") }}</dt><dd class="mono">{{ SHORTCUT_EXAMPLES.one }}</dd>
      <dt>{{ t("instance.shortcut.chord") }}</dt><dd class="mono">{{ SHORTCUT_EXAMPLES.chord }}</dd>
      <dt>{{ t("instance.shortcut.two") }}</dt><dd class="mono">{{ SHORTCUT_EXAMPLES.two }}</dd>
      <dt>{{ t("instance.shortcut.several") }}</dt><dd class="mono">{{ SHORTCUT_EXAMPLES.several }}</dd>
      <dt>{{ t("instance.shortcut.noneKey") }}</dt><dd class="mono">{{ SHORTCUT_NONE }}</dd>
      <dt>{{ t("instance.shortcut.byDefault") }}</dt><dd>{{ t("instance.shortcut.emptyField") }}</dd>
    </dl>
    <i18n-t keypath="instance.shortcut.grammar" tag="p" class="instance-panel__text"><template #meta><code>{{ SHORTCUT_EXAMPLES.meta }}</code></template><template #alt><code>{{ SHORTCUT_EXAMPLES.alt }}</code></template></i18n-t>
  </BaseFold>
</template>
