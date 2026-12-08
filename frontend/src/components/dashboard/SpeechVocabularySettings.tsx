import React, { useCallback, useEffect, useState } from 'react';
import { api, type SpeechVocabularyEntry } from '../../services/api';
import { AdminSectionCard } from './AdminUI';

const split = (value: string) => value.split(',').map(v => v.trim()).filter(Boolean);
const EMPTY = { canonical: '', kind: 'term' as SpeechVocabularyEntry['kind'], language: 'any', aliases: '', alternatives: '', ordinary_cues: '', product_name: '' };
const INPUT = 'w-full border border-[#DDE2DE] rounded-lg px-2 py-1.5 text-xs bg-white';

/** Speech spelling aliases and terms. Product names themselves come from the published catalog. */
export const SpeechVocabularySettings: React.FC = () => {
  const [entries, setEntries] = useState<SpeechVocabularyEntry[]>([]);
  const [names, setNames] = useState<string[]>([]);
  const [languages, setLanguages] = useState<string[]>(['any']);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState('');
  const [message, setMessage] = useState('');

  const load = useCallback(async () => {
    try {
      const data = await api.getSpeechVocabulary();
      setEntries(data.entries); setNames(data.published_names); setLanguages(data.languages);
    } catch (e) { setMessage(e instanceof Error ? e.message : 'Speech vocabulary could not be loaded.'); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const save = async (id: string, data: Partial<SpeechVocabularyEntry>) => {
    setMessage('');
    try {
      await api.saveSpeechVocabulary(data, id || undefined);
      setForm(EMPTY); setEditing(''); setMessage('Saved.');
      await load();
    } catch (e) { setMessage(e instanceof Error ? e.message : 'Not saved.'); }
  };
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    void save(editing, { canonical: form.canonical, kind: form.kind, language: form.language, product_name: form.product_name,
      aliases: split(form.aliases), alternatives: split(form.alternatives), ordinary_cues: split(form.ordinary_cues) });
  };
  const edit = (e: SpeechVocabularyEntry) => {
    setEditing(e.id);
    setForm({ canonical: e.canonical, kind: e.kind, language: e.language, product_name: e.product_name,
      aliases: e.aliases.join(', '), alternatives: e.alternatives.join(', '), ordinary_cues: e.ordinary_cues.join(', ') });
  };
  const field = (key: keyof typeof EMPTY, label: string) => (
    <label className="text-[11px] font-semibold text-[#545E59]">{label}
      <input aria-label={label} className={INPUT} value={form[key]} onChange={e => setForm({ ...form, [key]: e.target.value })} />
    </label>
  );

  return (
    <AdminSectionCard className="p-4 space-y-3">
      <div>
        <h3 className="text-sm font-bold text-[#191D1B]">Speech vocabulary</h3>
        <p className="text-[11px] text-[#68716D]">Company and published product names are added automatically{names.length ? `: ${names.join(', ')}` : ''}. Add pronunciations, mis-hearings and business terms here. Do not enter personal or confidential information.</p>
      </div>
      <form onSubmit={submit} className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        {field('canonical', 'Correct spelling')}
        <label className="text-[11px] font-semibold text-[#545E59]">Type
          <select aria-label="Type" className={INPUT} value={form.kind} onChange={e => setForm({ ...form, kind: e.target.value as SpeechVocabularyEntry['kind'] })}>
            <option value="term">Business term</option><option value="product">Product name</option><option value="company">Company name</option>
          </select>
        </label>
        <label className="text-[11px] font-semibold text-[#545E59]">Language
          <select aria-label="Language" className={INPUT} value={form.language} onChange={e => setForm({ ...form, language: e.target.value })}>
            {languages.map(code => <option key={code} value={code}>{code === 'any' ? 'Any' : code}</option>)}
          </select>
        </label>
        {field('aliases', 'Pronunciations (always corrected)')}
        {field('alternatives', 'Mis-hearings (corrected with context)')}
        {field('ordinary_cues', 'Keep original near these words')}
        {field('product_name', 'Related product (terms only)')}
        <div className="flex items-end gap-2 sm:col-span-2">
          <button type="submit" disabled={form.canonical.trim().length < 2} className="px-3 py-1.5 rounded-lg bg-[#126D65] text-white text-xs font-bold disabled:opacity-40 cursor-pointer">{editing ? 'Save changes' : 'Add entry'}</button>
          {editing && <button type="button" onClick={() => { setEditing(''); setForm(EMPTY); }} className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] text-xs cursor-pointer">Cancel</button>}
          {message && <span role="status" className="text-[11px] text-[#545E59]">{message}</span>}
        </div>
      </form>
      <div className="max-h-64 overflow-auto divide-y divide-[#EEF1EE]">
        {entries.map(e => (
          <div key={e.id} className="flex flex-wrap items-center gap-2 py-1.5 text-xs">
            <span className={`font-semibold ${e.enabled ? 'text-[#191D1B]' : 'text-[#9AA29E] line-through'}`}>{e.canonical}</span>
            <span className="text-[#68716D] flex-1">{[e.kind, e.language === 'any' ? '' : e.language, ...e.aliases, ...e.alternatives].filter(Boolean).join(' · ')}</span>
            <button type="button" onClick={() => edit(e)} className="text-[#126D65] underline cursor-pointer">Edit</button>
            <button type="button" onClick={() => void save(e.id, { enabled: !e.enabled })} className="text-[#126D65] underline cursor-pointer">{e.enabled ? 'Disable' : 'Enable'}</button>
          </div>
        ))}
      </div>
    </AdminSectionCard>
  );
};
