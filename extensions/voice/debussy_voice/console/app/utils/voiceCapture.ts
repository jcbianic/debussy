// The microphone, as the browser gives it (getUserMedia and MediaRecorder), and the recording as 16 kHz mono samples. Opened only by a
// call that a gesture of the Director makes, and its tracks stopped as the recording ends or is dropped: the light of the browser goes out.
// What the tests replace by a `VoiceCapture`; the real one is proved by the e2e, with the browser's fake device.
import { VOICE_RATE, voiceMono } from "./voiceWav";

export interface VoiceRecording {
  /** Ends the recording and gives what was said, 16 kHz mono. */
  stop(): Promise<Float32Array>;
  /** Ends it and drops it. */
  cancel(): void;
}

export interface VoiceCapture {
  /** Whether this browser can record (no MediaRecorder: no microphone is offered). */
  supported(): boolean;
  /** Asks for the microphone and starts recording; rejects as the browser does (`NotAllowedError`: the Director refused). */
  start(): Promise<VoiceRecording>;
}

/** The recording decoded by an offline context of 16 kHz, which resamples as it decodes; its channels mixed into one. */
async function samples(recorded: Blob): Promise<Float32Array> {
  const decoded = await new OfflineAudioContext(1, 1, VOICE_RATE).decodeAudioData(await recorded.arrayBuffer());
  return voiceMono(Array.from({ length: decoded.numberOfChannels }, (_, i) => decoded.getChannelData(i)));
}

export const voiceBrowser: VoiceCapture = {
  supported: () => typeof MediaRecorder !== "undefined" && typeof OfflineAudioContext !== "undefined" && !!navigator.mediaDevices?.getUserMedia,
  async start() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => chunks.push(e.data);
    const release = () => stream.getTracks().forEach((t) => t.stop());
    recorder.start();
    return {
      stop: () => new Promise<Float32Array>((resolve, reject) => {
        recorder.onstop = () => { release(); samples(new Blob(chunks, { type: recorder.mimeType })).then(resolve, reject); };
        if (recorder.state === "inactive") recorder.onstop(new Event("stop")); else recorder.stop();
      }),
      cancel() { recorder.onstop = null; if (recorder.state !== "inactive") recorder.stop(); release(); },
    };
  },
};
