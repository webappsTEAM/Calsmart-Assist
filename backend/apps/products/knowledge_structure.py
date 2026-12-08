"""Structured, document-derived product knowledge.

Turns a product's published knowledge documents (its own, plus shared documents an
administrator approved for it) into typed sections: overview, modules, workflows,
architecture, technology and so on. Nothing is generated: every section is a
heading and body copied from a published document, with its source. Sections that
carry credentials or setup secrets are excluded and reported for administrators.

Labels used for customers:
- documented: text from a published CALDIM product document;
- verified: a capability whose evidence an administrator approved;
- catalog: the approved product catalog record.
"""
import hashlib
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# (kind, customer-facing title, heading cues). Order matters: the first match wins.
KINDS: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ('excluded', '', ('credential', 'password', 'environment variable', 'env var', 'secret',
                      'demo application access', '.env', 'self-hosting', 'urls & ports')),
    ('limitations', 'Limitations', ('limitation', 'constraint', 'known issue', 'out of scope', 'not supported',
                                    'boundary', 'caveat')),
    ('proposed', 'Planned and proposed functionality', ('roadmap', 'future', 'planned', 'upcoming', 'proposed',
                                                       'next phase', 'enhancement')),
    ('workflow', 'How it works', ('workflow', 'pipeline', 'process flow', 'end-to-end', 'lifecycle', 'how it works',
                                  'how ', 'flow', 'journey', 'operational sequence')),
    ('architecture', 'Architecture', ('architecture', 'topology', 'system design', 'data flow', 'inter-module',
                                      'linkage', 'component')),
    ('modules', 'Modules', ('module', 'functional subsystem', 'subsystems', 'functionalities')),
    ('technology', 'Technologies', ('tech stack', 'technology', 'technologies', 'frontend', 'backend', 'database',
                                    'infrastructure', 'stack', 'storage', 'framework', 'ai /', 'devops')),
    ('roles', 'User roles', ('role', 'rbac', 'user type', 'persona', 'access control', 'permission')),
    ('integrations', 'Integrations', ('integration', 'interface', 'third-party', 'connector', 'api ', 'apis', 'webhook')),
    ('rules', 'Business rules', ('business rule', 'validation', 'policy', 'policies', 'compliance', 'governance')),
    ('reports', 'Reports and analytics', ('report', 'dashboard', 'analytics', 'kpi', 'insight')),
    ('inputs', 'Inputs', ('input', 'data capture', 'ingestion', 'intake')),
    ('outputs', 'Outputs', ('output', 'deliverable', 'export', 'generated')),
    ('problems', 'Problems addressed', ('problem', 'challenge', 'pain point')),
    ('benefits', 'Business benefits', ('benefit', 'value', 'advantage', 'impact', 'why ', 'different', 'outcome')),
    ('use_cases', 'Use cases', ('use case', 'scenario', 'application', 'industr', 'example')),
    ('implementation', 'Implementation', ('implementation', 'deployment', 'deploy', 'installation', 'setup',
                                          'hosting', 'requirement')),
    ('customization', 'Customization', ('customi', 'configur', 'extensib', 'white-label', 'multi-tenant')),
    ('features', 'Key capabilities', ('feature', 'capabilit', 'highlight', 'functionality', 'what it does', 'engine')),
    ('overview', 'Overview', ('overview', 'introduction', 'executive summary', 'project description', 'about',
                              'purpose', 'what is', 'summary', 'solves')),
)
KIND_TITLES = {kind: title for kind, title, _ in KINDS}
# Sections an expo visitor can be shown in a product introduction, in order.
INTRO_KINDS = ('overview', 'problems', 'modules', 'features', 'workflow', 'architecture', 'technology',
               'use_cases', 'inputs', 'outputs', 'reports', 'roles', 'integrations', 'benefits', 'limitations')

_MD_HEADING = re.compile(r'^(#{1,6})\s+(.+?)\s*#*\s*$')
_PAGE = re.compile(r'^\s*(?:--- Page \d+ ---|.{0,120}\bPage \d+(?:\s*/\s*\d+)?)\s*$')
_PDF_SECTION = re.compile(r'^(\d{1,2})\.\s+([A-Z][^.]{2,60})$')
_PDF_MODULE = re.compile(r'^(?:Module \d+\s*[:.]\s*.{3,110}|\d{2} [A-Z][^.]{3,110})$')
_PDF_GROUP = re.compile(r'^[A-Z] · [A-Z].{3,80}$')
_BOX = re.compile(r'^[\s│┌┐└┘├┤┬┴┼─═║╔╗╚╝╠╣╦╩╬]+$')
_BULLET = re.compile(r'^\s*(?:[-*•]|\d+[.)])\s+')
_LIST_ITEM = re.compile(r'^\s*(?:[-*•]|\d+[.)])\s+\*\*(.+?)\*\*\s*[:—–-]?\s*(.*)$')
_STEP = re.compile(r'^\s*(?:\d+[.)]|[-*•])\s+(.+)$')


def _clean_title(title: str) -> str:
    title = re.sub(r'[*`]+', '', title or '').strip()
    # Leading numbering only ("2.1 Backend", "03 Module"), never part of a name such as "3D Visualization".
    title = re.sub(r'^(?:Module\s+\d+\s*[:.]|\d{1,2}(?:\.\d+)*\.?(?=\s)|[A-Z] ·)\s*', '', title).strip()
    # "users (User, Employee & Role Management)" -> the readable name in brackets
    code_named = re.fullmatch(r'[a-z][\w.]*(?:\s*[&,/]\s*[a-z][\w.]*)*\s*\((.{4,})\)', title)
    if code_named:
        title = code_named.group(1)
    title = strip_code_refs(title)
    # "apps.bom — Engineering BOM Ingestion" -> "Engineering BOM Ingestion"
    parts = re.split(r'\s+[—–]\s+', title, maxsplit=1)
    if len(parts) == 2 and re.fullmatch(r'[\w./-]+', parts[0]) and ('.' in parts[0] or '_' in parts[0]):
        title = parts[1]
    return title.strip(' :—–-')


def classify(title: str) -> Optional[str]:
    low = ' ' + (title or '').casefold() + ' '
    for kind, _, cues in KINDS:
        if any(cue in low for cue in cues):
            return kind
    return None


@dataclass
class Section:
    id: str
    title: str
    raw_title: str
    level: int
    kind: str
    body: str
    document_id: str
    document_title: str
    parent: Optional['Section'] = None
    children: List['Section'] = field(default_factory=list)
    excluded_reason: str = ''

    @property
    def source(self) -> str:
        return f'{self.document_title} — {self.raw_title}'

    def full_text(self, limit: int = 0) -> str:
        """Body plus descendant headings and bodies, as markdown."""
        parts = [self.body.strip()] if self.body.strip() else []
        for child in self.children:
            if child.excluded_reason:
                continue
            inner = child.full_text()
            parts.append(f'**{child.title}**' + (f'\n{inner}' if inner else ''))
        text = '\n\n'.join(p for p in parts if p)
        return shorten_markdown(text, limit) if limit else text

    def summary(self, limit: int = 260) -> str:
        return summarize(self.full_text(), limit)

    def display(self, limit: int = 420) -> str:
        """Summary for prose; the table itself (as markdown) when the section is a table."""
        if is_table(self.body):
            lead = summarize('\n'.join(l for l in self.body.splitlines() if not l.lstrip().startswith('|')), 200)
            return ((lead + '\n\n') if lead else '') + table_markdown(self.body)
        return self.summary(limit)


@dataclass
class ModuleItem:
    title: str
    summary: str
    detail: str
    source: str
    document_title: str
    section_id: str = ''


@dataclass
class ProductKnowledge:
    product_id: str
    documents: List[Tuple[str, str]]
    sections: List[Section]
    excluded: List[Tuple[str, str, str]]
    modules: List[ModuleItem]

    def of_kind(self, kind: str) -> List[Section]:
        """Top-most sections of one kind (descendants of the same kind are inside them)."""
        found = []
        for s in self.sections:
            if s.kind != kind:
                continue
            p, nested = s.parent, False
            while p is not None:
                if p.kind == kind:
                    nested = True
                    break
                p = p.parent
            if not nested:
                found.append(s)
        return found

    @property
    def kinds_present(self) -> List[str]:
        present = {s.kind for s in self.sections if (s.body.strip() or s.children)}
        if self.modules:
            present.add('modules')
        return [k for k, _, _ in KINDS if k in present and k != 'excluded']

    def find(self, section_id: str) -> Optional[Section]:
        return next((s for s in self.sections if s.id == section_id), None)


# --- Text helpers ---------------------------------------------------------------------------

def _join_wrapped(lines: List[str]) -> str:
    """Re-join hard-wrapped PDF lines; markdown lists, tables and blank lines are kept."""
    out: List[str] = []
    for line in lines:
        stripped = line.rstrip()
        if not stripped.strip() or _BOX.match(stripped):
            if out and out[-1] != '':
                out.append('')
            continue
        structural = bool(_BULLET.match(stripped) or stripped.lstrip().startswith(('|', '>', '```', '#')))
        if (out and out[-1] and not structural and not out[-1].lstrip().startswith(('|', '```'))
                and not re.search(r'[.:!?;)]$', out[-1]) and len(out[-1]) > 40):
            out[-1] = out[-1] + ' ' + stripped.strip()
        else:
            out.append(stripped)
    return '\n'.join(out).strip()


def plain_text(text: str) -> str:
    text = re.sub(r'```.*?```', ' ', text or '', flags=re.S)
    text = re.sub(r'\$([^$]{1,60})\$', r'\1', text)
    text = re.sub(r'\\(?:text|mathrm)\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\rightarrow|\\to', '→', text)
    text = re.sub(r'[*`#>]+', '', text)
    text = re.sub(r'^\s*(?:[-•]|\d+[.)])\s*', '', text, flags=re.M)
    text = re.sub(r'\s*\|\s*', ' — ', text)
    text = re.sub(r'(?:\s*—\s*){2,}', ' — ', text)
    # PDF banners such as "E N T E R P R I S E  P L A T F O R M" are letter-spaced headings, not prose.
    text = re.sub(r'\b(?:[A-Z] ){4,}[A-Z]\b(?:\s+(?:[A-Z] ){2,}[A-Z]\b)*', ' ', text)
    return re.sub(r'\s+', ' ', text).strip(' —')


_CODE_REF = re.compile(r'\s*\((?=[^)]*(?:\.(?:py|ts|tsx|js|jsx|json|pt|md)\b|/))[^)]*\)')


def strip_code_refs(text: str) -> str:
    """Remove parenthesised source-file references, e.g. '(workers/ingest.py, api/v1/x.py)'."""
    return re.sub(r'\s{2,}', ' ', _CODE_REF.sub('', text or '')).strip()


def is_table(text: str) -> bool:
    rows = [l for l in (text or '').splitlines() if l.strip()]
    return bool(rows) and sum(1 for l in rows if l.lstrip().startswith('|')) >= max(3, len(rows) // 2)


def table_markdown(text: str, max_rows: int = 12) -> str:
    rows = [l.strip() for l in (text or '').splitlines() if l.lstrip().startswith('|')]
    return '\n'.join(rows[:max_rows + 2])


def summarize(text: str, limit: int = 260) -> str:
    """First sentences of a passage, whole sentences where possible. Wording unchanged."""
    lines = [l for l in (text or '').splitlines() if l.strip() and not set(l.strip()) <= set('|-: ')]
    prose = [l for l in lines if not l.lstrip().startswith('|')]
    flat = strip_code_refs(plain_text('\n'.join(prose or lines)))
    if len(flat) <= limit:
        return flat
    cut = flat[:limit]
    end = max(cut.rfind('. '), cut.rfind('; '))
    return cut[:end + 1] if end > limit // 3 else cut.rsplit(' ', 1)[0] + '…'


def shorten_markdown(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = cut.rfind('\n')
    return (cut[:end] if end > limit // 2 else cut.rsplit(' ', 1)[0]) + '\n\n…'


def steps_of(section: Section, limit: int = 12) -> List[str]:
    """Documented ordered steps: numbered or bulleted lines, or an arrow chain."""
    kids = [c for c in section.children if not c.excluded_reason]
    if len(kids) >= 3 and all(not c.children for c in kids):
        return [c.title for c in kids][:limit]
    text = section.full_text()
    # Only the first list: a later, separate list (for example "module linkages") is another topic.
    candidates, started = [], False
    for line in text.splitlines():
        m = _STEP.match(line)
        if m and len(m.group(1)) > 3:
            candidates.append((len(line) - len(line.lstrip()), m.group(1)))
            started = True
        elif started and line.strip() and not line.startswith((' ', '\t')):
            break
    top = min((indent for indent, _ in candidates), default=0)
    steps = [strip_code_refs(plain_text(item)) for indent, item in candidates if indent == top]
    if len(steps) < 3:
        chain = next((l for l in text.splitlines() if l.count('→') >= 2 or l.count('->') >= 2), '')
        if chain:
            steps = [plain_text(p) for p in re.split(r'→|->', chain) if plain_text(p)]
    return steps[:limit]


def list_items(text: str) -> List[Tuple[str, str]]:
    """'- **Name**: description' style items."""
    return [(plain_text(m.group(1)).strip(' :'), plain_text(m.group(2)))
            for m in (_LIST_ITEM.match(l) for l in (text or '').splitlines()) if m]


# --- Parsing -------------------------------------------------------------------------------

def parse_document(text: str, document_id: str, document_title: str) -> List[Section]:
    from apps.products.management.commands.register_product_documents import credential_findings
    lines = [l for l in (text or '').splitlines() if not _PAGE.match(l)]
    markdown = sum(1 for l in lines if _MD_HEADING.match(l)) >= 3
    headings: List[Tuple[int, int, str]] = []          # (line index, level, raw title)
    i = 0
    seen_section = False
    while i < len(lines):
        line = lines[i].strip()
        m = _MD_HEADING.match(line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2).strip()))
        elif not markdown:
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ''
            if re.fullmatch(r'\d{1,2}', line) and nxt and len(nxt) <= 60 and not nxt.endswith('.'):
                headings.append((i, 1, nxt))
                lines[i + 1] = ''
                seen_section = True
            elif _PDF_SECTION.match(line) and len(line.split()) <= 9:
                headings.append((i, 1, line))
                seen_section = True
            elif _PDF_GROUP.match(line) and seen_section:
                headings.append((i, 2, line))
            elif _PDF_MODULE.match(line) and seen_section and len(line.split()) <= 14:
                headings.append((i, 3, line))
        i += 1
    sections: List[Section] = []
    stack: List[Section] = []
    intro_end = headings[0][0] if headings else len(lines)
    intro = _join_wrapped(lines[:intro_end])
    if intro and len(plain_text(intro)) > 60:
        sections.append(Section(id=_sid(document_id, -1), title='Overview', raw_title='Introduction', level=0,
                                kind='overview', body=intro, document_id=document_id, document_title=document_title))
    for n, (start, level, raw) in enumerate(headings):
        end = headings[n + 1][0] if n + 1 < len(headings) else len(lines)
        body = _join_wrapped(lines[start + 1:end])
        while stack and stack[-1].level >= level:
            stack.pop()
        parent = stack[-1] if stack else None
        title = _clean_title(raw)
        if n == 0 and level == 1 and (markdown or start < 5):
            kind = 'document'                    # the document's own title: a neutral container
        else:
            kind = classify(title) or (parent.kind if parent and parent.kind not in ('overview', 'document')
                                       else 'features')
        if parent is not None and parent.kind == 'modules' and kind not in ('excluded', 'limitations', 'proposed'):
            kind = 'module'
        if parent is not None and parent.kind == 'module' and kind not in ('excluded',):
            kind = 'module'
        section = Section(id=_sid(document_id, start), title=title or raw, raw_title=raw.strip('# ').strip(),
                          level=level, kind=kind, body=body, document_id=document_id,
                          document_title=document_title, parent=parent)
        if kind == 'excluded' or (parent is not None and parent.excluded_reason):
            section.excluded_reason = 'setup or credentials section'
        elif credential_findings(body) or _SECRET_ROW.search(body):
            section.excluded_reason = 'contains credential-like values'
        if parent is not None:
            parent.children.append(section)
        sections.append(section)
        stack.append(section)
    if not headings and not sections and len(plain_text(text)) > 60:
        sections.append(Section(id=_sid(document_id, 0), title='Overview', raw_title='Document', level=0,
                                kind='overview', body=_join_wrapped(lines), document_id=document_id,
                                document_title=document_title))
    return sections


def _sid(document_id: str, line: int) -> str:
    return hashlib.sha1(f'{document_id}:{line}'.encode()).hexdigest()[:12]


def _norm(title: str) -> set:
    return {w for w in re.findall(r'[a-z0-9]+', title.casefold()) if len(w) > 2 and w not in ('and', 'the', 'module')}


_NESTED_HEAD = re.compile(r'^(\s*)(?:(\d+)[.)]|[-*•])\s+\*\*(.+?)\*\*\s*[:—–-]?\s*(.*)$')


def nested_items(text: str) -> List[Tuple[str, str]]:
    """Top-level '1. **Name**' items with their indented detail lines.

    Used when a module section lists several modules inside one heading (for example
    "Backend Modules" holding numbered sub-modules). Requires numbered items, or bullet
    items that each carry indented detail, so 'Backend:'/'Explanation:' label lists are not
    mistaken for modules.
    """
    lines = (text or '').splitlines()
    heads = [(i, m) for i, l in enumerate(lines) for m in [_NESTED_HEAD.match(l)] if m]
    if len(heads) < 2:
        return []
    top = min(len(m.group(1)) for _, m in heads)
    heads = [(i, m) for i, m in heads if len(m.group(1)) == top]
    if len(heads) < 2:
        return []
    items = []
    for n, (i, m) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        detail = [l for l in lines[i + 1:end] if l.strip()]
        items.append((m.group(3), '\n'.join(([m.group(4)] if m.group(4).strip() else []) + detail), bool(detail),
                      bool(m.group(2))))
    numbered = all(num for *_, num in items)
    if not numbered and not all(has for _, _, has, _ in items):
        return []
    return [(title, detail) for title, detail, _, _ in items]


def _modules_from(sections: List[Section]) -> List[ModuleItem]:
    items: List[ModuleItem] = []
    roots = [s for s in sections if s.kind == 'modules' and not s.excluded_reason
             and (s.parent is None or s.parent.kind != 'modules')]
    for root in roots:
        leaves = []

        def walk(node):
            kids = [c for c in node.children if not c.excluded_reason]
            if not kids and node is not root:
                leaves.append(node)
            for c in kids:
                if c.kind in ('module', 'modules', 'features') or node is root:
                    walk(c)
        walk(root)
        if leaves:
            for leaf in leaves:
                if leaf.kind in ('limitations', 'proposed'):
                    continue
                inner = nested_items(leaf.body)
                if inner:
                    for name, detail in inner:
                        items.append(ModuleItem(title=_clean_title(name), summary=summarize(detail, 240),
                                                detail=detail, source=leaf.source, document_title=leaf.document_title,
                                                section_id=leaf.id))
                    continue
                items.append(ModuleItem(title=leaf.title, summary=leaf.summary(240), detail=leaf.full_text(1800),
                                        source=leaf.source, document_title=leaf.document_title, section_id=leaf.id))
        else:
            named = list_items(root.body)
            if not named:
                named = [(plain_text(l), '') for l in root.body.splitlines()
                         if l.strip() and len(l.strip()) <= 70 and not l.strip().endswith('.')
                         and not l.strip().startswith('|')]
            for name, desc in named:
                if name:
                    items.append(ModuleItem(title=_clean_title(name), summary=summarize(desc, 240), detail=desc,
                                            source=root.source, document_title=root.document_title, section_id=root.id))
    return items


def _dedupe(items: List[ModuleItem]) -> List[ModuleItem]:
    kept: List[ModuleItem] = []
    for item in items:
        words = _norm(item.title)
        twin = next((k for k in kept if words and len(words & _norm(k.title)) / max(1, len(words | _norm(k.title))) >= 0.6), None)
        if twin is None:
            kept.append(item)
        elif len(item.detail) > len(twin.detail) and twin.document_title == item.document_title:
            kept[kept.index(twin)] = item
    return kept


_CACHE: Dict[Tuple, ProductKnowledge] = {}


def published_documents(product_id) -> List:
    from apps.knowledge.models import KnowledgeDocument
    from apps.products.evidence import applicable_document_ids
    ids = applicable_document_ids(product_id)
    return list(KnowledgeDocument.objects.filter(id__in=ids, is_active=True, status='published')
                .only('id', 'title', 'raw_text', 'updated_at').order_by('title'))


def product_knowledge(product) -> ProductKnowledge:
    """Structured knowledge for one product from its published, associated documents."""
    docs = published_documents(product.id)
    key = (str(product.id),) + tuple((str(d.id), hashlib.sha256((d.raw_text or '').encode()).hexdigest()) for d in docs)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    sections: List[Section] = []
    for doc in docs:
        sections.extend(parse_document(doc.raw_text or '', str(doc.id), doc.title))
    visible = [s for s in sections if not s.excluded_reason]
    excluded = [(s.document_title, s.raw_title, s.excluded_reason) for s in sections
                if s.excluded_reason and not (s.parent and s.parent.excluded_reason)]
    knowledge = ProductKnowledge(product_id=str(product.id), documents=[(str(d.id), d.title) for d in docs],
                                 sections=visible, excluded=excluded, modules=_dedupe(_modules_from(sections)))
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[key] = knowledge
    return knowledge


def search_sections(knowledge: ProductKnowledge, question: str, kinds=None, limit: int = 3) -> List[Section]:
    """Rank sections by shared words with the question (titles weigh triple)."""
    stop = set('what does do the and for with this that how can are is it its of to in a an my me our your about '
               'you show tell explain please which there their have has will would could should detail detailed '
               'all every each complete give more'.split())
    words = {w for w in re.findall(r'[a-z0-9]+', (question or '').casefold()) if len(w) > 2 and w not in stop}
    scored = []
    for index, s in enumerate(knowledge.sections):
        if kinds and s.kind not in kinds:
            continue
        title_words = set(re.findall(r'[a-z0-9]+', s.title.casefold()))
        body_words = set(re.findall(r'[a-z0-9]+', s.body.casefold()))
        score = 3 * len(words & title_words) + len(words & body_words)
        if score and (s.body.strip() or s.children):
            scored.append((score, -index, s))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [s for _, _, s in scored[:limit]]


def coverage(product) -> dict:
    """Real documented-section counts for administrators."""
    k = product_knowledge(product)
    counts = {kind: len(k.of_kind(kind)) for kind in INTRO_KINDS if kind != 'modules'}
    counts['modules'] = len(k.modules)
    missing = [KIND_TITLES[kind] for kind in INTRO_KINDS if not counts.get(kind)]
    return {'documented_sections': counts, 'documented_modules': len(k.modules),
            'missing_information': missing,
            'excluded_sections': [{'document': d, 'section': t, 'reason': r} for d, t, r in k.excluded]}


_SECRET_ROW = re.compile(r'(?:\b|_)(?:password|passwd|pwd|api[_ ]?key|secret[_ ]?key|access[_ ]?token)\b[`\'"]?\s*'
                         r'(?:[:=|]\s*\S|`[^`\s]{3,}`)', re.I)


def sensitive_text(text: str) -> bool:
    """True when a passage carries credential-like values and must never reach a prompt or a visitor."""
    from apps.products.management.commands.register_product_documents import credential_findings
    return bool(credential_findings(text or '') or _SECRET_ROW.search(text or ''))
