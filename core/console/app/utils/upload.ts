// A file the Director chose, as the gateway takes it with a message (a session's, a card's, a board's). Tested by `pnpm test`.
/** The name a file was given when it was sent, from the name the media keeps it under (a prefix of 12 hex digits and a dash). */
export const attachedName = (kept: string): string => kept.replace(/^[0-9a-f]{12}-/, "");

/** A file the Director chose, as the gateway takes it: its name and its bytes in base64. */
export async function toUpload(file: File): Promise<{ name: string; data: string }> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return { name: file.name, data: btoa(binary) };
}
