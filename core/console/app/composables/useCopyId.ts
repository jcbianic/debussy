// Copying an id: the clipboard is an effect, so the page does it (`BaseCopyId` only emits), and a toast says what was copied. The text that
// reaches the clipboard is the id, exactly: `copyText` is the one place that decides it.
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
