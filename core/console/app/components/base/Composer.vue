<script setup lang="ts">
// Write and send: a text area, the last send's error, the button. The component's attributes go to the text area. `optional`: the
// text may be empty (the button still sends). Bound to `files` (v-model:files), it also takes files, by the button, a drop or a paste
// (an image copied): they wait as chips, each removable, and the button sends them alone.
defineOptions({ inheritAttrs: false });
const props = withDefaults(defineProps<{ placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; rows?: number; optional?: boolean }>(),
  { placeholder: "", busy: false, failure: "", label: "Envoyer", icon: "i-lucide-send", rows: 3, optional: false });
const text = defineModel<string>({ required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
defineEmits<{ submit: [] }>();
const picker = ref<HTMLInputElement | null>(null);
const add = (more: Iterable<File> | null | undefined) => { if (files.value && more) files.value = [...files.value, ...more]; };
const onPick = (e: Event) => { const input = e.target as HTMLInputElement; add(input.files); input.value = ""; };
const onPaste = (e: ClipboardEvent) => { const pasted = [...(e.clipboardData?.files ?? [])]; if (files.value && pasted.length) { e.preventDefault(); add(pasted); } };
const over = ref(false);   // a file is above: the form says it takes it
const onDrop = (e: DragEvent) => { over.value = false; if (files.value) add(e.dataTransfer?.files); };
const canSend = computed(() => props.optional || !!text.value.trim() || !!files.value?.length);
</script>

<template>
  <form class="form-stack form-stack--start" data-test="composer" :data-drop="(over && files) || undefined" @submit.prevent="$emit('submit')" @paste="onPaste" @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="onDrop">
    <div v-if="files" class="composer__files">
      <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-paperclip" label="Joindre" data-test="attach" @click="picker?.click()" />
      <input ref="picker" type="file" multiple hidden data-test="picker" @change="onPick">
      <BasePill v-for="(f, i) in files" :key="i" outline data-test="chip">
        {{ f.name }}
        <UButton size="xs" color="neutral" variant="link" icon="i-lucide-x" :aria-label="`Retirer ${f.name}`" data-test="chip-remove" @click="files = files.filter((_, j) => j !== i)" />
      </BasePill>
    </div>
    <UTextarea v-model="text" class="field-wide" :rows="rows" :placeholder="placeholder" v-bind="$attrs" />
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <UButton type="submit" :label="label" :icon="icon" :loading="busy" :disabled="!canSend" />
  </form>
</template>
