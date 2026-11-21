<script setup lang="ts">
// The extensions the instance declares, one card each: its name, its state as it loaded (loaded, off, absent, failed) and, when it is
// not loaded as declared, why; « Discuter » opens a composer under it, to talk to the agent with this extension in context. A last
// entry talks of the extensions in general (install, compare, repair). Nothing here changes a state: that is said to the agent, which
// edits debussy.toml. The composer sends (`ask`) and the page opens the session. A presenter.
import type { InstanceExtension } from "../../utils/instance";

defineProps<{ extensions: readonly InstanceExtension[]; talking: string | null | undefined; busy: boolean; failure: string }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ open: [name: string | null]; close: []; ask: [] }>();
</script>

<template>
  <section class="instance-extensions" data-test="extensions">
    <p v-if="!extensions.length" class="instance-extensions__none" data-test="extensions-none">L'instance ne déclare aucune extension.</p>
    <ul v-else class="instance-extensions__list">
      <li v-for="e in extensions" :key="e.name" class="instance-extension" :data-state="e.state" :data-current="talking === e.name || undefined" :data-test="`extension-${e.name}`">
        <div class="instance-extension__row">
          <div class="instance-extension__info">
            <b class="mono">{{ e.name }}</b>
            <BasePill :tone="extensionState(e).tone" :data-test="`extension-${e.name}-state`">{{ extensionState(e).label }}</BasePill>
            <p v-if="extensionWhy(e)" class="instance-extension__why" :data-test="`extension-${e.name}-why`">{{ extensionWhy(e) }}</p>
          </div>
          <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-message-square" label="Discuter" :data-test="`extension-${e.name}-talk`" @click="$emit('open', e.name)" />
        </div>
        <div v-if="talking === e.name" class="instance-extension__ask">
          <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" label="Ouvrir la conversation" optional
                        placeholder="Que voulez-vous en faire ? (facultatif)" :aria-label="`Ce que vous voulez dire à l'agent de l'extension ${e.name}`" data-test="extension-ask" @submit="$emit('ask')" />
          <div class="instance-extension__sugg">
            <UButton v-for="s in extensionSuggestions(e)" :key="s" size="xs" color="neutral" variant="soft" :label="s" data-test="extension-suggestion" @click="draft = s" />
            <UButton size="xs" color="neutral" variant="ghost" label="Fermer" data-test="extension-close" @click="$emit('close')" />
          </div>
        </div>
      </li>
    </ul>
    <div class="instance-extension instance-extension--general" :data-current="talking === null || undefined" data-test="extensions-general">
      <UButton v-if="talking !== null" color="neutral" variant="outline" icon="i-lucide-plus" label="Discuter des extensions (installer, comparer, dépanner…)" data-test="extensions-general-talk" @click="$emit('open', null)" />
      <div v-else class="instance-extension__ask">
        <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" label="Ouvrir la conversation" optional
                      placeholder="De quoi voulez-vous parler ? (facultatif)" aria-label="Ce que vous voulez dire à l'agent des extensions" data-test="extension-ask" @submit="$emit('ask')" />
        <div class="instance-extension__sugg">
          <UButton v-for="s in extensionSuggestions(null)" :key="s" size="xs" color="neutral" variant="soft" :label="s" data-test="extension-suggestion" @click="draft = s" />
          <UButton size="xs" color="neutral" variant="ghost" label="Fermer" data-test="extension-close" @click="$emit('close')" />
        </div>
      </div>
    </div>
  </section>
</template>
