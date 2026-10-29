// Chien de garde du flux : chaque signe de vie (ping, snapshot) réarme le délai ; s'il expire, le flux est muet.
export const STREAM_SILENCE_MS = 45_000;

export function createWatchdog(onExpire: () => void, delayMs = STREAM_SILENCE_MS) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const stop = () => { clearTimeout(timer); timer = undefined; };
  const arm = () => { stop(); timer = setTimeout(() => { timer = undefined; onExpire(); }, delayMs); };
  return { arm, stop };
}
