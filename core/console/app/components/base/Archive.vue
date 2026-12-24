<script setup lang="ts">
const props = defineProps<{ busy: boolean }>();
const emit = defineEmits<{ archive: [reason: string] }>();
const root = ref<HTMLElement>();
const confirming = ref(false);
const reason = ref("");
// `busy` is the card's, shared with its change of type: only an archiving sent from here takes the focus back when it falls.
const sent = ref(false);
// The focus brings the field alone to the screen: the buttons under it are asked for with the whole block.
const focusOn = async (test: string) => { await nextTick(); root.value?.querySelector<HTMLElement>(`[data-test=${test}]`)?.focus(); root.value?.scrollIntoView?.({ block: "nearest" }); };
function ask() { confirming.value = true; void focusOn("archive-reason"); }
function cancel() {
  if (props.busy) return;
  confirming.value = false; reason.value = ""; sent.value = false;
  void focusOn("archive");
}
function send() {
  if (props.busy) return;
  sent.value = true;
  emit("archive", reason.value);
}
/** Keeps the key from what else it would close (the rail's open section, the mobile panel); closed, the block lets it through. */
function escape(e: KeyboardEvent) {
  if (!confirming.value) return;
  e.preventDefault(); e.stopPropagation();
  if (!e.isComposing) cancel();
}
// Still here once the send is over: it was refused.
watch(() => props.busy, (busy) => {
  if (busy || !sent.value) return;
  sent.value = false;
  void focusOn("archive-reason");
});
</script>

<template>
  <form ref="root" class="archive" @submit.prevent="send" @keydown.esc="escape">
    <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-archive" :label="$t('shell.archive.archive')" data-test="archive" @click="ask" />
    <template v-else>
      <UInput v-model="reason" size="sm" class="archive__reason" :placeholder="$t('shell.archive.why')" :aria-label="$t('shell.archive.reason')" :readonly="busy" enterkeyhint="done" autocomplete="off" data-test="archive-reason" />
      <UButton type="submit" size="sm" color="neutral" icon="i-lucide-archive" :label="$t('shell.archive.confirm')" :loading="busy" data-test="archive-confirm" />
      <UButton size="sm" color="neutral" variant="ghost" :label="$t('shell.archive.cancel')" :disabled="busy" data-test="archive-cancel" @click="cancel" />
    </template>
  </form>
</template>
