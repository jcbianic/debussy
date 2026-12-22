export function useCopyId() {
  const toast = useToast();
  return async (id: string) => {
    const done = await copyText(id);
    toast.add(done ? { title: "Identifiant copié", description: id } : { title: "Copie impossible", description: id, color: "error" });
  };
}
