import { describe, expect, it } from 'vitest';
import { correctTranscript, replaceLast, type CorrectionRule } from './speechCorrection';
import { preferenceName, recognitionLocale, resolveVoice } from './voiceOutput';

const rule = (canonical: string, extra: Partial<CorrectionRule> = {}): CorrectionRule =>
  ({ canonical, kind: 'product', in_scope: false, aliases: [], alternatives: [], ordinary_cues: [], ...extra });
const RULES = [
  rule('CALDIM', { kind: 'company', in_scope: true, alternatives: ['calcium', 'call dim'], ordinary_cues: ['food', 'contains', 'bone', 'carbonate'] }),
  rule('CALTIMS', { alternatives: ['call times'], ordinary_cues: ['hours'] }),
  rule('CALBUY', { alternatives: ['call by'], ordinary_cues: ['tomorrow'] }),
  rule('CalSteel', { alternatives: ['call steel'] }),
  rule('Interior Management'),
  rule('timesheet', { kind: 'term' }),
];
const fix = (text: string, rules = RULES, heard: string[] = []) => correctTranscript(text, rules, heard);

describe('conservative transcript correction', () => {
  it('V07 corrects a probable company or product mis-hearing when context supports it', () => {
    expect(fix('Tell me about calcium products.').text).toBe('Tell me about CALDIM products.');
    expect(fix('show a demo of call steel').text).toBe('show a demo of CalSteel');
    expect(fix('what is calcium', RULES, ['what is CALDIM']).text).toBe('what is CALDIM');
    const scoped = RULES.map(r => (r.canonical === 'CALTIMS' ? { ...r, in_scope: true } : r));
    expect(fix('how does call times work', scoped).text).toBe('how does CALTIMS work');
    expect(fix('cal tims and cal steel and caldim').text).toBe('CALTIMS and CalSteel and CALDIM');
  });

  it('V08 leaves genuine references to calcium alone, without even a suggestion', () => {
    for (const text of ['Which food contains calcium?', 'We stock calcium carbonate products.']) {
      expect(fix(text)).toEqual({ text, applied: [], suggestions: [] });
    }
  });

  it('only suggests when the evidence is unclear', () => {
    for (const text of ['What is calcium?', 'Can you call by the product team']) {
      const result = fix(text);
      expect(result.text).toBe(text);
      expect(result.suggestions).toHaveLength(1);
    }
  });

  it('V09 keeps ordinary words, including multi-word product names spoken as words', () => {
    const text = 'Our product team wants interior management and a Timesheet for employee management';
    expect(fix(text).text).toBe(text);
  });

  it('V17 never changes numbers, amounts, dates, negation or measurements', () => {
    const text = 'Payroll is not required: Rs 2,50,000 by 12/01/2027, 25.4 mm plates, 3 tonnes, no GRN.';
    expect(fix(text).text).toBe(text);
    expect(fix(`${text} Show calcium products.`).text).toBe(`${text} Show CALDIM products.`);
    expect(fix('call, times are fine').text).toBe('call, times are fine');   // never across punctuation
  });

  it('V06 keeps Tamil and Hindi mixed speech in its own script', () => {
    const tamil = 'எங்க factory-க்கு attendance system வேணும், payroll வேண்டாம்';
    const hindi = 'हमें inventory software नहीं चाहिए';
    expect(fix(tamil).text).toBe(tamil);
    expect(fix(hindi).text).toBe(hindi);
    expect(fix('எனக்கு cal steel demo வேணும்').text).toBe('எனக்கு CalSteel demo வேணும்');
  });

  it('undo replaces only the last whole word', () => {
    expect(replaceLast('CALDIM and CALDIMS and CALDIM', 'CALDIM', 'calcium')).toBe('CALDIM and CALDIMS and calcium');
    expect(replaceLast('nothing here', 'CALDIM', 'calcium')).toBe('nothing here');
  });
});

describe('Indian English preference and voices', () => {
  it('V03 uses en-IN and V05 leaves other languages unforced', () => {
    expect(recognitionLocale('en', 'en-US')).toBe('en-IN');
    expect(recognitionLocale('auto', 'en-GB')).toBe('en-IN');
    expect(recognitionLocale('auto', 'ta-IN')).toBe('ta-IN');
    expect(recognitionLocale('auto', 'fr-FR')).toBe('fr-FR');
    expect(recognitionLocale('hi', 'en-US')).toBe('hi-IN');
    expect(preferenceName('en')).toBe('English — India');
  });

  it('V19 picks an Indian English voice only when one exists, and reports the fallback', () => {
    const voice = (name: string, lang: string) => ({ voiceURI: name, name, lang, default: false, localService: true });
    expect(resolveVoice([voice('US', 'en-US'), voice('IN', 'en-IN')], 'en-IN')).toMatchObject({ match: 'exact', voice: { lang: 'en-IN' } });
    expect(resolveVoice([voice('US', 'en-US')], 'en-IN')).toMatchObject({ match: 'language', voice: { lang: 'en-US' } });
    expect(resolveVoice([voice('FR', 'fr-FR')], 'en-IN').voice).toBeNull();
  });
});
