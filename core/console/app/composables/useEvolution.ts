export function useEvolution() {
  const gateway = useGateway();
  const own = ref<string | null>(null);
  if (!import.meta.server) {
    gateway<{ boards: { is_self: boolean; name: string }[] }>("/api/boards").then((l) => { const self = l.boards.find((b) => b.is_self); own.value = self ? self.name ?? "" : null; }, () => { own.value = null; });
  }
  return {
    available: computed(() => own.value !== null),
    target: computed(() => own.value ?? ""),
    async ask(text: string, files: File[], from: string): Promise<Schemas["Requested"]> {
      return gateway<Schemas["Requested"]>("/api/cards/requests", { method: "POST", body: { text, files: await Promise.all(files.map(toUpload)), asked_from: from } });
    },
    async tell(card: number, text: string, files: File[]): Promise<Schemas["Told"]> {
      return gateway<Schemas["Told"]>(`/api/cards/${card}/handler`, { method: "POST", body: { text, files: await Promise.all(files.map(toUpload)) } });
    },
    open(from: string): Promise<Schemas["CardListing"]> {
      return gateway<Schemas["CardListing"]>("/api/cards", { query: { asked_from: from, open: true } });
    },
  };
}
