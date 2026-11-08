// L'instance qui tourne (lue une fois, partagée sous la clé "instance" : la page et l'entrée de navigation la lisent toutes deux), et
// ses mises à jour (useInstanceUpdate).
export function useInstance() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance", () => api.about());
  const { data: about, error } = asyncData;
  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return { ready, about, error, ...useInstanceUpdate() };
}
