// Conservative, local correction of speech-recognition output. Runs only on newly
// finalised text, never calls a service, and only ever rewrites the matched name:
// numbers, negation, measurements and every other word are left byte-for-byte.

export type CorrectionRule = {
  canonical: string;
  kind: 'company' | 'product' | 'term';
  in_scope: boolean;
  aliases: string[];        // approved pronunciations/abbreviations: always applied
  alternatives: string[];   // mis-hearings that are also ordinary words: need context
  ordinary_cues: string[];  // words showing the ordinary meaning was meant
};
export type Correction = { from: string; to: string };
export type CorrectionResult = { text: string; applied: Correction[]; suggestions: Correction[] };

type Token = { word: string; start: number; end: number };
type Match = { start: number; end: number; first: number; last: number; rule: CorrectionRule; contextual: boolean };

// A following word that makes the heard word a product/company reference ("calcium products").
const NAMED_AFTER = new Set(['product', 'products', 'platform', 'platforms', 'software', 'module', 'modules', 'solution', 'solutions', 'demo', 'app', 'application', 'company']);
// Preceding words that introduce a name ("a demo of calcium", "a product called calcium").
const NAMED_BEFORE = ['demo of', 'demo for', 'product called', 'product named', 'platform called', 'software called', 'company called'];

const tokenize = (text: string): Token[] =>
  Array.from(text.matchAll(/[\p{L}\p{M}\p{N}]+/gu), m => ({ word: m[0].toLocaleLowerCase(), start: m.index, end: m.index + m[0].length }));
const key = (value: string) => tokenize(value).map(t => t.word).join('');
// Words of one phrase are separated only by spaces or hyphens, never by punctuation.
const contiguous = (text: string, tokens: Token[], first: number, last: number) => {
  for (let i = first; i < last; i++) if (!/^[\s-]+$/.test(text.slice(tokens[i].end, tokens[i + 1].start))) return false;
  return true;
};

function findMatches(text: string, tokens: Token[], rules: CorrectionRule[]): Match[] {
  const matches: Match[] = [];
  const add = (first: number, last: number, rule: CorrectionRule, contextual: boolean) =>
    matches.push({ start: tokens[first].start, end: tokens[last].end, first, last, rule, contextual });
  for (const rule of rules) {
    // Spacing/casing variants of a one-word brand name ("cal steel" -> "CalSteel"). Multi-word
    // names are ordinary words when spoken, so their casing is left alone.
    const brand = rule.kind !== 'term' && !/\s/.test(rule.canonical) ? key(rule.canonical) : '';
    const phrases = [
      ...rule.aliases.map(p => ({ words: tokenize(p).map(t => t.word), contextual: false })),
      ...rule.alternatives.map(p => ({ words: tokenize(p).map(t => t.word), contextual: true })),
    ].filter(p => p.words.length);
    for (let i = 0; i < tokens.length; i++) {
      if (brand) {
        let joined = '';
        for (let j = i; j < Math.min(tokens.length, i + 3); j++) {
          joined += tokens[j].word;
          if (joined === brand && contiguous(text, tokens, i, j)) add(i, j, rule, false);
          if (joined.length >= brand.length) break;
        }
      }
      for (const phrase of phrases) {
        const last = i + phrase.words.length - 1;
        if (last < tokens.length && phrase.words.every((w, n) => tokens[i + n].word === w) && contiguous(text, tokens, i, last)) {
          add(i, last, rule, phrase.contextual);
        }
      }
    }
  }
  return matches.sort((a, b) => a.start - b.start || b.end - a.end);
}

/** 'apply' with positive evidence, 'keep' when the ordinary meaning is indicated, else 'suggest'. */
function judge(text: string, tokens: Token[], match: Match, heardAlternatives: string[]): 'apply' | 'keep' | 'suggest' {
  const before = text.slice(0, match.start);
  const sentenceStart = Math.max(...['.', '?', '!', '।', '\n'].map(c => before.lastIndexOf(c))) + 1;
  const rest = text.slice(match.end).search(/[.?!।\n]/);
  const sentence = text.slice(sentenceStart, rest < 0 ? text.length : match.end + rest);
  const words = new Set(tokenize(sentence).map(t => t.word));
  if (match.rule.ordinary_cues.some(c => words.has(c.toLocaleLowerCase()))) return 'keep';
  const wanted = key(match.rule.canonical);
  if (heardAlternatives.some(a => key(a).includes(wanted))) return 'apply';       // the recognizer's own alternative
  if (match.rule.kind === 'product' && match.rule.in_scope) return 'apply';       // that product's own chat
  const next = tokens[match.last + 1];
  if (next && NAMED_AFTER.has(next.word) && contiguous(text, tokens, match.last, match.last + 1)) return 'apply';
  const lead = tokens.slice(Math.max(0, match.first - 2), match.first).map(t => t.word).join(' ');
  return NAMED_BEFORE.includes(lead) ? 'apply' : 'suggest';
}

export function correctTranscript(text: string, rules: CorrectionRule[], heardAlternatives: string[] = []): CorrectionResult {
  const result: CorrectionResult = { text, applied: [], suggestions: [] };
  if (!text || !rules.length) return result;
  const tokens = tokenize(text);
  let out = ''; let copied = 0; let covered = 0;
  for (const match of findMatches(text, tokens, rules)) {
    if (match.start < covered) continue;
    covered = match.end;
    const from = text.slice(match.start, match.end);
    const to = match.rule.canonical;
    if (from === to) continue;
    const verdict = match.contextual ? judge(text, tokens, match, heardAlternatives) : 'apply';
    if (verdict === 'keep') continue;
    if (verdict === 'suggest') { result.suggestions.push({ from, to }); continue; }
    out += text.slice(copied, match.start) + to; copied = match.end;
    // Casing or spacing tidy-ups are not worth a notice.
    if (key(from) !== key(to)) result.applied.push({ from, to });
  }
  result.text = out + text.slice(copied);
  return result;
}

/** Replace the last whole-word occurrence (used by Undo and by accepting a suggestion). */
export function replaceLast(text: string, from: string, to: string): string {
  const escaped = from.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const found = Array.from(text.matchAll(new RegExp(`(?<![\\p{L}\\p{N}])${escaped}(?![\\p{L}\\p{N}])`, 'gu'))).pop();
  return found ? text.slice(0, found.index) + to + text.slice(found.index + from.length) : text;
}
