<script setup lang="ts">
const { repository, check, checking, failure } = useInstanceRepository();
const now = useNow();
const clock = () => now.value;   // the pill words its times in its popover: the header is not drawn again every second
const { t } = useI18n();
const toast = useToast();
async function copy(command: string) {
  const done = await copyText(command);
  toast.add(done ? { title: t("instance.repository.copied"), description: command } : { title: t("instance.repository.copyFailed"), description: command, color: "error" });
}
</script>

<template>
  <InstanceRepositoryPill :repository="repository" :clock="clock" :checking="checking" :failure="failure" @check="check" @copy="copy" />
</template>
