export async function stubClipboard(act: () => void): Promise<string[]> {
  const written: string[] = [];
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async (t: string) => { written.push(t); } } });
  act();
  await new Promise((r) => setTimeout(r, 0));
  return written;
}
