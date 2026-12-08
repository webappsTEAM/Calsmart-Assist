"""Score recognition results before and after the vocabulary changes. Offline; calls no service.

    python score.py results.csv

CSV columns: id, speaker, condition, reference, before, after, before_ms, after_ms
"reference" is what the speaker actually said; "before"/"after" are the transcripts shown.
Names and terms to measure are read from terms.txt (one per line, "name:" or "term:" prefix).
"""
import csv
import re
import sys
from pathlib import Path


def words(text):
    return re.findall(r'[^\s.,?!;:"()]+', (text or '').casefold())


def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
    return row[-1]


def count(phrase, text):
    return len(re.findall(r'(?<!\w)' + re.escape(phrase.casefold()) + r'(?!\w)', (text or '').casefold()))


def score(rows, field, groups):
    errors = total = false_names = 0
    hit = {k: 0 for k in groups}
    expected = {k: 0 for k in groups}
    latency = []
    for row in rows:
        reference = words(row['reference'])
        errors += edit_distance(reference, words(row[field]))
        total += len(reference)
        for kind, phrases in groups.items():
            for phrase in phrases:
                want = count(phrase, row['reference'])
                got = count(phrase, row[field])
                expected[kind] += want
                hit[kind] += min(want, got)
                if kind == 'name':
                    false_names += max(0, got - want)   # a name written that was never said
        value = (row.get(f'{field}_ms') or '').strip()
        if value:
            latency.append(float(value))

    def ratio(top, bottom):
        return f'{100 * top / bottom:.1f}% ({top}/{bottom})' if bottom else 'not measured'

    return {'utterances': len(rows), 'word error rate': ratio(errors, total),
            'product-name recognition': ratio(hit['name'], expected['name']),
            'terminology recognition': ratio(hit['term'], expected['term']),
            'names written but not said': false_names,
            'mean latency (ms)': f'{sum(latency) / len(latency):.0f}' if latency else 'not measured'}


def main(path):
    groups = {'name': [], 'term': []}
    for line in (Path(__file__).parent / 'terms.txt').read_text(encoding='utf-8').splitlines():
        kind, _, phrase = line.partition(':')
        if kind in groups and phrase.strip():
            groups[kind].append(phrase.strip())
    with open(path, encoding='utf-8-sig', newline='') as handle:
        rows = [r for r in csv.DictReader(handle) if (r.get('reference') or '').strip()]
    if not rows:
        sys.exit('No results to score.')
    for condition in ['all'] + sorted({r['condition'] for r in rows}):
        chosen = rows if condition == 'all' else [r for r in rows if r['condition'] == condition]
        print(f'\n== {condition} ==')
        before, after = score(chosen, 'before', groups), score(chosen, 'after', groups)
        for metric in before:
            print(f'{metric:28} before: {before[metric]!s:22} after: {after[metric]}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'results.csv')
