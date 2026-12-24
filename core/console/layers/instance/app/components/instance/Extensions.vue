<script setup lang="ts">
import type { InstanceExtension } from "../../utils/instance";

defineProps<{ extensions: readonly InstanceExtension[] | undefined; talking: string | null | undefined; busy: boolean; failure: string; settings?: Readonly<Record<string, string>> }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ open: [name: string | null]; close: []; ask: [] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section class="instance-extensions" data-test="extensions">
    <p v-if="!extensions?.length" class="instance-extensions__none" data-test="extensions-none">{{ extensions ? t("instance.extension.none") : "…" }}</p>
    <ul v-else class="instance-extensions__list">
      <li v-for="e in extensions" :key="e.name" class="instance-extension" :data-state="e.state" :data-current="talking === e.name || undefined" :data-test="`extension-${e.name}`">
        <div class="instance-extension__row">
          <div class="instance-extension__info">
            <b class="mono">{{ e.name }}</b>
            <BasePill :tone="extensionState(e, tongue).tone" :data-test="`extension-${e.name}-state`">{{ extensionState(e, tongue).label }}</BasePill>
            <p v-if="extensionWhy(e, tongue)" class="instance-extension__why" :data-test="`extension-${e.name}-why`">{{ extensionWhy(e, tongue) }}</p>
          </div>
          <UButton v-if="settings?.[e.name]" size="sm" color="neutral" variant="outline" icon="i-lucide-settings" :label="t('instance.extension.settings')" :to="settings?.[e.name]" :data-test="`extension-${e.name}-settings`" />
          <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-message-square" :label="t('instance.extension.talk')" :data-test="`extension-${e.name}-talk`" @click="$emit('open', e.name)" />
        </div>
        <div v-if="talking === e.name" class="instance-extension__ask">
          <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" :label="t('instance.extension.open')" optional
                        :placeholder="t('instance.extension.placeholder')" :aria-label="t('instance.extension.aria', { name: e.name })" data-test="extension-ask" @submit="$emit('ask')" />
          <div class="instance-extension__sugg">
            <UButton v-for="s in extensionSuggestions(e, tongue)" :key="s" size="xs" color="neutral" variant="soft" :label="s" data-test="extension-suggestion" @click="draft = s" />
            <UButton size="xs" color="neutral" variant="ghost" :label="t('instance.extension.close')" data-test="extension-close" @click="$emit('close')" />
          </div>
        </div>
      </li>
    </ul>
    <div class="instance-extension instance-extension--general" :data-current="talking === null || undefined" data-test="extensions-general">
      <UButton v-if="talking !== null" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('instance.extension.general')" data-test="extensions-general-talk" @click="$emit('open', null)" />
      <div v-else class="instance-extension__ask">
        <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" :label="t('instance.extension.open')" optional
                      :placeholder="t('instance.extension.generalPlaceholder')" :aria-label="t('instance.extension.generalAria')" data-test="extension-ask" @submit="$emit('ask')" />
        <div class="instance-extension__sugg">
          <UButton v-for="s in extensionSuggestions(null, tongue)" :key="s" size="xs" color="neutral" variant="soft" :label="s" data-test="extension-suggestion" @click="draft = s" />
          <UButton size="xs" color="neutral" variant="ghost" :label="t('instance.extension.close')" data-test="extension-close" @click="$emit('close')" />
        </div>
      </div>
    </div>
  </section>
</template>
