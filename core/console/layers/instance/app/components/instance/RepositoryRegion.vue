<script setup lang="ts">
const { repository, check, checking, failure } = useInstanceRepository();
const now = useNow();
const clock = () => now.value;   // the pill words its times in its popover: the header is not drawn again every second
const { copy } = useNotify();
</script>

<template>
  <InstanceRepositoryPill :repository="repository" :clock="clock" :checking="checking" :failure="failure" @check="check" @copy="copy" />
</template>
