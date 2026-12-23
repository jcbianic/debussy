<script setup lang="ts">
const { repository, check, checking, failure, pull, pulling, pulled, refusal, clear } = useInstanceRepository();
const open = ref(false);
watch(open, (is) => { if (!is) clear(); });
const now = useNow();
const clock = () => now.value;   // the pill words its times in its popover: the header is not drawn again every second
const { copy } = useNotify();
</script>

<template>
  <InstanceRepositoryPill v-model:open="open" :repository="repository" :clock="clock" :checking="checking" :failure="failure" :pulling="pulling" :pulled="pulled" :refusal="refusal"
                          @check="check" @copy="copy" @pull="pull" />
</template>
