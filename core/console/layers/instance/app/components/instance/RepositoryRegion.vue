<script setup lang="ts">
// The region of the header's repository pill (ADR 0104 D3): it reads the instance's repository through useInstanceRepository (the
// Instance page's rail reads the same key), checks it on demand and copies the command the gateway gives, as it came. It takes nothing, binds no key.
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
