// Chat-input bookkeeping for dictation. The composer stays the single source of truth:
// recognised text is appended to whatever is in the input, interim (unconfirmed) words
// are shown after it and replaced rather than appended, and anything the user typed is
// never overwritten.

export type LiveDraft = {
  committed: string;  // input text without interim words
  interim: string;    // unconfirmed browser-recognition words shown after committed
  applied: string;    // the value this module last wrote to the input
  snapshot: string;   // input text when the recording started
  edited: boolean;    // the user changed the input during this recording
};

export const joinText = (a: string, b: string) => {
  const left = a.replace(/\s+$/, ''); const right = b.trim();
  if (!right) return a;
  if (!left) return right;
  return `${left} ${right}`;
};

export const render = (d: LiveDraft) => joinText(d.committed, d.interim);

export function begin(current: string): LiveDraft {
  return { committed: current, interim: '', applied: current, snapshot: current, edited: false };
}

/** Accept edits the user made to the input since the last write. */
export function sync(d: LiveDraft, current: string): LiveDraft {
  if (current === d.applied) return d;
  let committed = current;
  if (d.interim) {
    const rendered = render({ ...d, committed: '' });
    if (current.endsWith(rendered)) committed = current.slice(0, current.length - rendered.length).replace(/\s+$/, '');
  }
  return { ...d, committed, interim: '', applied: current, edited: true };
}

export function appendFinal(d: LiveDraft, text: string): LiveDraft {
  const next = { ...d, committed: joinText(d.committed, text), interim: '' };
  return { ...next, applied: render(next) };
}

export function setInterim(d: LiveDraft, text: string): LiveDraft {
  const next = { ...d, interim: text.trim() };
  return { ...next, applied: render(next) };
}

/** Value after Cancel: the pre-recording draft, or the user's own edits if they made any. */
export function cancelValue(d: LiveDraft, current: string): string {
  const s = sync(d, current);
  return s.edited ? s.committed : s.snapshot;
}

const normalise = (word: string) => word.toLocaleLowerCase().replace(/[\p{P}\p{S}]+/gu, '');

/**
 * Drops words at the start of `next` that repeat the end of `previous` (audio overlap at a
 * forced segment cut, or a provider repeating a boundary phrase). `minWords` avoids
 * removing a single legitimately repeated word at a natural pause.
 */
export function dedupeOverlap(previous: string, next: string, minWords = 2, maxWords = 8): string {
  const prev = previous.trim().split(/\s+/).filter(Boolean);
  const words = next.trim().split(/\s+/).filter(Boolean);
  for (let k = Math.min(maxWords, prev.length, words.length); k >= minWords; k--) {
    const tail = prev.slice(prev.length - k).map(normalise);
    const head = words.slice(0, k).map(normalise);
    if (tail.every(Boolean) && tail.join(' ') === head.join(' ')) return words.slice(k).join(' ');
  }
  return words.join(' ');
}
