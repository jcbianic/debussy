export const copyText = async (text: string, write: (t: string) => Promise<void> = (t) => navigator.clipboard.writeText(t)): Promise<boolean> => {
  try { await write(text); return true; } catch { return false; }
};

export function useCopyId() {
  const toast = useToast();
  return async (id: string) => {
    const done = await copyText(id);
    toast.add(done ? { title: "Identifiant copié", description: id } : { title: "Copie impossible", description: id, color: "error" });
  };
}
