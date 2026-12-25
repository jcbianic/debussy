// The board the instance evolves by, its own: the shell reads the boards on every page and says which it is (`provideEvolution`, app/layouts/default.vue), so no
// page reads them again to know whether the gesture is there. Said once mounted: the server draws no gesture, and the browser hydrates onto the same.
import type { Schemas } from "~/utils/gateway.gen";

const ownBoard = () => useState<string | null>("evolution-board", () => null);

/** Said by the shell: the boards it reads, as they are read. */
export function provideEvolution(boards: Ref<readonly { is_self: boolean; name: string }[]>) {
  const own = ownBoard();
  onMounted(() => watch(boards, (all) => { own.value = all.find((b) => b.is_self)?.name ?? null; }, { immediate: true }));
}

export function useEvolution() {
  const gateway = useGateway();
  const own = ownBoard();
  return {
    available: computed(() => own.value !== null),
    target: computed(() => own.value ?? ""),
    /** `last` (card 669): read the board's last ended cards, as many; 0, a free request. */
    async ask(text: string, files: File[], from: string, last = 0): Promise<Schemas["Requested"]> {
      return gateway<Schemas["Requested"]>("/api/cards/requests", { method: "POST", body: { text, files: await Promise.all(files.map(toUpload)), asked_from: from, ...(last > 0 && { last }) } });
    },
    async tell(card: number, text: string, files: File[]): Promise<Schemas["Told"]> {
      return gateway<Schemas["Told"]>(`/api/cards/${card}/handler`, { method: "POST", body: { text, files: await Promise.all(files.map(toUpload)) } });
    },
    open(from: string): Promise<Schemas["CardListing"]> {
      return gateway<Schemas["CardListing"]>("/api/cards", { query: { asked_from: from, open: true } });
    },
  };
}
