<script setup lang="ts">
// Write to a session. The message to a session that runs is read by its next run. Files join it by the button, a drop or a paste (an
// image copied); they wait as chips, each removable, and a message may be files alone.
defineProps<{ live: boolean; busy: boolean; failure: string }>();
const text = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ submit: [] }>();
const picker = ref<HTMLInputElement | null>(null);
const add = (more: Iterable<File> | null | undefined) => { if (more) files.value = [...files.value, ...more]; };
const onPick = (e: Event) => { const input = e.target as HTMLInputElement; add(input.files); input.value = ""; };
const onPaste = (e: ClipboardEvent) => { const pasted = [...(e.clipboardData?.files ?? [])]; if (pasted.length) { e.preventDefault(); add(pasted); } };
</script>

<template>
  <div class="composer" data-test="composer" @paste="onPaste" @dragover.prevent @drop.prevent="add(($event as DragEvent).dataTransfer?.files)">
    <div class="composer__files">
      <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-paperclip" label="Joindre" data-test="attach" @click="picker?.click()" />
      <input ref="picker" type="file" multiple hidden data-test="picker" @change="onPick">
      <BasePill v-for="(f, i) in files" :key="i" outline data-test="chip">
        {{ f.name }}
        <UButton size="xs" color="neutral" variant="link" icon="i-lucide-x" :aria-label="`Retirer ${f.name}`" data-test="chip-remove" @click="files = files.filter((_, j) => j !== i)" />
      </BasePill>
    </div>
    <BaseComposer v-model="text" :busy="busy" :failure="failure" :optional="files.length > 0" :placeholder="live ? 'Le message sera lu par le prochain run…' : 'Écrire à la session…'" data-test="message" @submit="$emit('submit')" />
  </div>
</template>
