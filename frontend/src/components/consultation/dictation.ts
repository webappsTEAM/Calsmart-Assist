// Live dictation building blocks: voice activity detection, bounded segmentation and WAV
// encoding. Pure TypeScript (no DOM), so the timing rules are unit-testable.
//
// Groq's transcription endpoint is file based, not streaming. "Live" dictation therefore
// cuts the recording into independently decodable WAV segments at natural pauses and
// transcribes each one while recording continues.

export type VadOptions = {
  initialSilenceMs: number;  // stop with "no speech" if nothing is heard this long after start
  endSilenceMs: number;      // stop after this much silence once speech was heard
  pauseMs: number;           // a pause this long is a segment boundary (live mode)
  minRms: number;            // absolute speech level floor (0..1 RMS)
  onsetMs: number;           // continuous voiced time before input counts as speech
};
export type SegmentOptions = { minMs: number; maxMs: number; overlapMs: number };
export type FinishReason = 'manual' | 'silence' | 'no-speech' | 'limit' | 'quota' | 'session';
export type Segment = {
  index: number;
  samples: Float32Array;
  startSample: number;
  overlap: boolean;   // starts with audio already sent in the previous segment
  final: boolean;
  voiced: boolean;    // contains speech (a final segment may be silent; it then only closes the recording)
};

export const DEFAULT_VAD: VadOptions = { initialSilenceMs: 8000, endSilenceMs: 2500, pauseMs: 700, minRms: 0.012, onsetMs: 150 };
export const DEFAULT_SEGMENT: SegmentOptions = { minMs: 8000, maxMs: 20000, overlapMs: 500 };
const PAD_MS = 300;

export function rms(data: Float32Array): number {
  let sum = 0;
  for (let i = 0; i < data.length; i++) sum += data[i] * data[i];
  return data.length ? Math.sqrt(sum / data.length) : 0;
}

/**
 * Energy-based voice activity detector with an adaptive noise floor. The floor only
 * learns from frames classified as non-speech, so steady background noise raises the
 * threshold while speech never trains it away.
 */
export class VoiceActivityDetector {
  private floor: number;
  private run = 0;
  elapsedMs = 0;
  silenceMs = 0;
  heard = false;
  private o: VadOptions;
  private ratio: number;
  constructor(options: VadOptions, ratio = 3) { this.o = options; this.ratio = ratio; this.floor = options.minRms / 3; }
  threshold() { return Math.max(this.o.minRms, this.floor * this.ratio); }
  /** Returns whether this frame is voiced. */
  push(level: number, frameMs: number): boolean {
    this.elapsedMs += frameMs;
    const voiced = level >= this.threshold();
    if (voiced) {
      this.run += frameMs;
      if (this.run >= this.o.onsetMs) this.heard = true;
      this.silenceMs = 0;
    } else {
      this.run = 0;
      this.silenceMs += frameMs;
      this.floor = this.floor * 0.95 + level * 0.05;
    }
    return voiced;
  }
  /** 'no-speech' or 'silence' when recording should end automatically. */
  verdict(): 'no-speech' | 'silence' | null {
    if (!this.heard && this.elapsedMs >= this.o.initialSilenceMs) return 'no-speech';
    if (this.heard && this.silenceMs >= this.o.endSilenceMs) return 'silence';
    return null;
  }
}

type DictationOptions = {
  sampleRate: number;
  live: boolean;
  vad: VadOptions;
  segment: SegmentOptions;
  maxMs: number;
  onSegment: (segment: Segment) => void;
  onFinish: (reason: FinishReason, heardSpeech: boolean) => void;
};

/** Collects audio frames, decides segment boundaries and the automatic stop. */
export class DictationSession {
  readonly vad: VoiceActivityDetector;
  private frames: Float32Array[] = [];
  private voiced: boolean[] = [];
  private offsets: number[] = [];
  private total = 0;
  private segStart = 0;
  private segOverlap = false;
  private index = 0;
  finished = false;
  level = 0;

  private o: DictationOptions;
  constructor(options: DictationOptions) { this.o = options; this.vad = new VoiceActivityDetector(options.vad); }

  private ms(samples: number) { return (samples / this.o.sampleRate) * 1000; }
  private samples(ms: number) { return Math.round((ms / 1000) * this.o.sampleRate); }

  push(frame: Float32Array) {
    if (this.finished) return;
    this.offsets.push(this.total);
    this.frames.push(frame);
    this.total += frame.length;
    this.level = rms(frame);
    this.voiced.push(this.vad.push(this.level, this.ms(frame.length)));
    const verdict = this.vad.verdict();
    if (verdict) return this.finish(verdict);
    if (this.ms(this.total) >= this.o.maxMs) return this.finish('limit');
    if (!this.o.live) return;
    const length = this.ms(this.total - this.segStart);
    if (length >= this.o.segment.minMs && this.vad.silenceMs >= this.o.vad.pauseMs && this.voicedMs(this.segStart, this.total) >= this.o.vad.onsetMs) {
      this.emit(this.total, false);
      this.segStart = this.total; this.segOverlap = false;
    } else if (length >= this.o.segment.maxMs) {
      this.emit(this.total, false);
      this.segStart = Math.max(0, this.total - this.samples(this.o.segment.overlapMs)); this.segOverlap = true;
    }
  }

  /** Ends the recording and emits the remaining audio (marked unvoiced when it holds no speech). */
  finish(reason: FinishReason) {
    if (this.finished) return;
    this.finished = true;
    const heard = this.vad.heard;
    if (heard && reason !== 'quota' && reason !== 'session') this.emit(this.total, true);
    this.o.onFinish(reason, heard);
  }

  /** Audio from a sample offset to the end (fallback after a failed live segment). */
  audioFrom(startSample: number): Float32Array { return this.trimmed(startSample, this.total); }

  private voicedMs(from: number, to: number) {
    let ms = 0;
    for (let i = 0; i < this.frames.length; i++) {
      if (this.offsets[i] >= from && this.offsets[i] < to && this.voiced[i]) ms += this.ms(this.frames[i].length);
    }
    return ms;
  }

  /** Copies [from, to) keeping at most PAD_MS of silence before the first and after the last voiced frame. */
  private trimmed(from: number, to: number): Float32Array {
    let first = -1; let last = -1;
    for (let i = 0; i < this.frames.length; i++) {
      if (this.offsets[i] < from || this.offsets[i] >= to || !this.voiced[i]) continue;
      if (first < 0) first = this.offsets[i];
      last = this.offsets[i] + this.frames[i].length;
    }
    const pad = this.samples(PAD_MS);
    const start = first < 0 ? from : Math.max(from, first - pad);
    const end = last < 0 ? to : Math.min(to, last + pad);
    const out = new Float32Array(Math.max(0, end - start));
    for (let i = 0; i < this.frames.length; i++) {
      const frame = this.frames[i]; const offset = this.offsets[i];
      const a = Math.max(start, offset); const b = Math.min(end, offset + frame.length);
      if (a < b) out.set(frame.subarray(a - offset, b - offset), a - start);
    }
    return out;
  }

  private emit(end: number, final: boolean) {
    const voiced = this.voicedMs(this.segStart, end) >= this.o.vad.onsetMs;
    const segment = { index: this.index++, samples: this.trimmed(this.segStart, end), startSample: this.segStart, overlap: this.segOverlap, final, voiced };
    this.o.onSegment(segment);
  }
}

/** Mono 16 kHz 16-bit PCM WAV: independently decodable by the server's ffmpeg step. */
export function encodeWav(samples: Float32Array, inputRate: number, outputRate = 16000): Blob {
  const ratio = inputRate / outputRate;
  const length = Math.max(0, Math.floor(samples.length / ratio));
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);
  const text = (offset: number, value: string) => { for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i)); };
  text(0, 'RIFF'); view.setUint32(4, 36 + length * 2, true); text(8, 'WAVE'); text(12, 'fmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, outputRate, true); view.setUint32(28, outputRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); text(36, 'data'); view.setUint32(40, length * 2, true);
  for (let i = 0; i < length; i++) {
    // Average the input samples covered by this output sample (simple anti-aliasing).
    const a = Math.floor(i * ratio); const b = Math.min(samples.length, Math.max(a + 1, Math.floor((i + 1) * ratio)));
    let sum = 0;
    for (let j = a; j < b; j++) sum += samples[j];
    const value = Math.max(-1, Math.min(1, sum / (b - a)));
    view.setInt16(44 + i * 2, value < 0 ? value * 0x8000 : value * 0x7fff, true);
  }
  return new Blob([buffer], { type: 'audio/wav' });
}
