// The artifact types the instance's `[artifacts] first` puts first on every board (card 556), under the key "instance-artifacts": a read of
// debussy.toml, made as the page opens (the file may change between two visits, never polled), and the problem when the list does not read.
export function useInstanceArtifacts() {
  const api = useInstanceApi();
  const asyncData = useRead("instance-artifacts", () => api.artifactsFirst());
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, artifacts: asyncData.data };
}
