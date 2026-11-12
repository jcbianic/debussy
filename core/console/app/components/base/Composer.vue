<script setup lang="ts">
// Write and send: a text area, the last send's error, the button. The component's attributes go to the text area. `optional`: the
// text may be empty (the button still sends). Bound to `files` (v-model:files), it also takes files, by the button, a drop or a paste
// (an image copied): they wait as chips, each removable, and the button sends them alone. Keys, the same everywhere: Enter sends and
// Shift+Enter breaks the line; Ctrl/Cmd+Enter always sends; on a touch screen Enter breaks the line, the button sends.
defineOptions({ inheritAttrs: false });
const props = withDefaults(defineProps<{ placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; rows?: number; optional?: boolean }>(),
  { placeholder: "", busy: false, failure: "", label: "Envoyer", icon: "i-lucide-send", rows: 3, optional: false });
const text = defineModel<string>({ required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
const emit = defineEmits<{ submit: [] }>();
const picker = ref<HTMLInputElement | null>(null);
const add = (more: Iterable<File> | null | undefined) => { if (files.value && more) files.value = [...files.value, ...more]; };
const onPick = (e: Event) => { const input = e.target as HTMLInputElement; add(input.files); input.value = ""; };
const onPaste = (e: ClipboardEvent) => { const pasted = [...(e.clipboardData?.files ?? [])]; if (files.value && pasted.length) { e.preventDefault(); add(pasted); } };
const over = ref(false);   // a file is above: the form says it takes it
const onDrop = (e: DragEvent) => { over.value = false; if (files.value) add(e.dataTransfer?.files); };
const canSend = computed(() => props.optional || !!text.value.trim() || !!files.value?.length);
const hint = useId();
const fine = ref(false);   // a precise pointer (a mouse, a physical keyboard): read once mounted, never on the server
onMounted(() => { fine.value = window.matchMedia?.("(pointer: fine)").matches ?? true; });
const onKeydown = (e: KeyboardEvent) => {
  const chord = e.ctrlKey || e.metaKey;
  if (e.key !== "Enter" || e.shiftKey || e.isComposing || e.keyCode === 229 || (!fine.value && !chord)) return;   // 229: a word being composed
  e.preventDefault();   // sent or not, Enter adds no line
  if (canSend.value && !props.busy && !e.repeat) emit("submit");   // a key held down sends once
};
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
    <UTextarea v-model="text" class="field-wide composer__area" autoresize :maxrows="8" :rows="rows" :placeholder="placeholder" :aria-describedby="fine ? hint : undefined" :aria-keyshortcuts="fine ? 'Enter Control+Enter Meta+Enter' : 'Control+Enter Meta+Enter'" v-bind="$attrs" @keydown="onKeydown" />
    <small v-if="fine" :id="hint" class="composer__hint" data-test="composer-hint">Entrée envoie · Maj+Entrée : nouvelle ligne</small>
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <UButton type="submit" :label="label" :icon="icon" :loading="busy" :disabled="!canSend" />
  </form>
</template>
