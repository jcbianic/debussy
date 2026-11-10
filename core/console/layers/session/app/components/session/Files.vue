<script setup lang="ts">
// The files attached to a message, under its text: an image and a video drawn (a click opens the image whole), any other file a link
// that opens it. Presenter: the gateway serves them (`sessionFileUrl`).
import type { AttachmentView } from "../../utils/sessions";

defineProps<{ session: string; files: AttachmentView[] }>();
</script>

<template>
  <div v-if="files.length" class="chat__files" data-test="files">
    <template v-for="f in files" :key="f.name">
      <a v-if="f.kind === 'image'" :href="sessionFileUrl(session, f.name)" target="_blank" rel="noopener" data-test="file-image">
        <img class="chat__media" :src="sessionFileUrl(session, f.name)" :alt="f.label">
      </a>
      <video v-else-if="f.kind === 'video'" class="chat__media" :src="sessionFileUrl(session, f.name)" controls preload="metadata" data-test="file-video" />
      <a v-else class="chat__file" :href="sessionFileUrl(session, f.name)" target="_blank" rel="noopener" data-test="file-link"><UIcon name="i-lucide-paperclip" class="icon-s" />{{ f.label }}</a>
    </template>
  </div>
</template>
