"""Product consultant: functional understanding, response planning and presentation.

Layers (each its own function, so they can be tested and reused):

1. Retrieval       - ``knowledge_structure.product_knowledge``: published documents associated
                     with the product ID, parsed into sections; credential/setup sections withheld.
2. Evidence        - ``product_chat.reviewed_evidence``: administrator-approved DATA-01 passages.
3. Understanding   - ``understand``: classifies documented modules into functional capabilities
                     (what a customer does with the product) and technical components (servers,
                     security, routing, helpers), and extracts plain-language statements with
                     developer artifacts (file paths, ports, code identifiers, generation dates,
                     workspace names) removed. Nothing is invented: every statement is a cleaned
                     sentence from a published document.
4. Planning        - ``plan_answer``: decides what to say for the visitor's question and depth.
5. Presentation    - ``render``: conversational markdown with sources consolidated (not repeated).
6. Speech          - ``speech_for``: natural narration of the same plan, without markdown,
                     sources, tables or metadata. No provider call is made for any of this.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# --- 3a. Cleaning documentation into customer language ----------------------------------------

_META_LINE = re.compile(
    r'^\s*(?:[-*]\s*)?\**\s*(?:generated(?: on)?|workspace|last updated|updated|version|author|prepared by|'
    r'document id|revision|date)\s*\**\s*:.*$', re.I | re.M)
_FENCE = re.compile(r'```.*?```', re.S)
_URL = re.compile(r'https?://\S+|\blocalhost:\d+\S*')
_CODE_SPAN = re.compile(r'`([^`]*)`')
_CODE_PAREN = re.compile(r'\s*\((?=[^()]*(?:`|\.(?:py|ts|tsx|js|jsx|json|md|env|ya?ml|sql|css|html|pt)\b|\w/\w+/|/api\b|'
                         r'https?://|\bport\b))[^()]*\)')
_PREP_CODE = re.compile(
    r'\s*\b(?:into|in|to|from|via|using|under|on|at|inside|within|through|by)\s+(?:the\s+|a\s+|an\s+)?`[^`]+`'
    r'(?:\s*(?:,|and|or|/|&|\+)\s*`[^`]+`)*'
    r'(?:\s+(?:object|objects|table|tables|file|files|folder|folders|directory|directories|function|functions|class|'
    r'classes|endpoint|endpoints|variable|variables|field|fields|collection|service|services|route|routes|alias|'
    r'array|key|keys|column|columns|path|paths|hook|component|components|schema|model|models))?', re.I)
_PORT = re.compile(r'\s*\b(?:on|at)\s+port\b\s*\d*', re.I)
_BULLET = re.compile(r'^\s*(?:[-*•]|\d+[.)])\s+')
_METADATA_PROSE = re.compile(r'\b(?:Generated|Generated on|Workspace|Prepared by|Last updated)\s*:', re.I)
_LABEL_PREFIX = re.compile(r'^(?:Explanation|Description|Purpose|Overview|Summary|Details?|Functionality)\s*:\s*', re.I)
_SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-Z])')


def _codelike(span: str, technical: bool = False) -> bool:
    s = span.strip()
    if not s:
        return True
    if technical:
        # Package and product names stay; paths, environment keys, ports and versions do not.
        return bool(re.search(r'(?:\w/\w.*\.\w+|^/|^\.|\\|^[A-Z0-9]+_[A-Z0-9_]+$|^[\^~><=]?\d[\w.^~-]*$|=|\(\))', s))
    return bool(re.search(r'[/\\._()=<>{}\[\]:@#$^~]|^[A-Z0-9_]{3,}$|[a-z][A-Z]|^-|\d', s)) or len(s) > 40


# General developer vocabulary (not product-specific): customer-facing lines prefer wording without it.
_JARGON = re.compile(r'\b(?:CRUD|endpoints?|APIs?|REST(?:ful)?|schemas?|middleware|quer(?:y|ies)|webhooks?|JSON|ORM|'
                     r'JWT|payloads?|controllers?|Recharts|Three\.js|React(?: Three Fiber)?|Node\.js|Express|'
                     r'M?S?SQL|PostgreSQL|MongoDB|Redux|axios|Zustand|Tailwind|Vite|Django|Flask|Prisma|'
                     r'Sequelize|Mongoose|bootstraps?|singleton|instantiates?)\b', re.I)
_CRUD_FOR = re.compile(r'\bCRUD(?: operations)? (?:for|on)\b', re.I)
_LEAD_LABEL = re.compile(r'^[A-Z][\w&/ -]{2,50}:\s+(?=[A-Z])')


def jargon_score(text: str) -> int:
    return len(_JARGON.findall(text or ''))


def customer_text(text: str, technical: bool = False) -> str:
    """Documentation wording with developer artifacts removed; meaning otherwise unchanged."""
    from apps.products.knowledge_structure import plain_text
    text = _FENCE.sub(' ', text or '')
    text = _META_LINE.sub('', text)
    text = _URL.sub('', text)
    text = _CODE_PAREN.sub('', text)
    if not technical:
        text = _PREP_CODE.sub('', text)
    text = _CODE_SPAN.sub(lambda m: '' if _codelike(m.group(1), technical) else m.group(1), text)
    text = _PORT.sub('', text)
    text = plain_text(text)
    if not technical:
        text = _CRUD_FOR.sub('creating, updating and deleting', text)
        text = re.sub(r'(?<=\w) CRUD\b', '', text)
        # Code constants in brackets go; camelCase identifiers read as words ('gracePeriodMinutes').
        text = re.sub(r'\s*\(\s*[A-Z][A-Z0-9]*_[A-Z0-9_]+\s*\)', '', text)
        text = re.sub(r'\b[a-z]+(?:[A-Z][a-z0-9]+){2,}\b',
                      lambda m: re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', m.group(0)).lower(), text)
    for _ in range(2):
        text = re.sub(r'\(\s*[,;/&+]*\s*\)', '', text)
        # Phrases left without their (removed) code object: "uploads stored under X." / "Uses X and Y".
        text = re.sub(r'\s+(?:stored|located|saved|kept|defined|served|exposed|placed)(?=\s*[.,;)]|\s*$)', '', text)
        text = re.sub(r'\b(uses|using|use|with|via|of|for|and)\s+(?:and|or)\s+', r'\1 ', text, flags=re.I)
        text = re.sub(r'\b(?:and|or|with|plus|via|using|including|into|from|in|to|as|the)\s*(?=[,.;:)])', '', text)
        text = re.sub(r'\s+([,.;:)])', r'\1', text)
        text = re.sub(r'([,;/&+])\s*(?=[,;.)])', '', text)
        text = re.sub(r'\(\s*', '(', text)
        text = re.sub(r'\s{2,}', ' ', text)
    return text.strip(' ,;:—-')


def _unit_lines(text: str) -> List[str]:
    """Bullet items and prose sentences of a passage; tables are not statements."""
    units, para = [], []
    for raw in (text or '').splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith('|') or set(line.strip()) <= set('-=*_'):
            if para:
                units.extend(_SENTENCE.split(' '.join(para)))
                para = []
            continue
        if _BULLET.match(line) or line.lstrip().startswith('#'):
            if para:
                units.extend(_SENTENCE.split(' '.join(para)))
                para = []
            units.append(_BULLET.sub('', line).strip())
        else:
            para.append(line.strip())
    if para:
        units.extend(_SENTENCE.split(' '.join(para)))
    return [u for u in units if u.strip()]


def statements(text: str, technical: bool = False, minimum: int = 25) -> List[str]:
    """Readable statements of a passage. Code-dominated sentences are left out (kept internally)."""
    out = []
    for unit in _unit_lines(text):
        if unit.lstrip().startswith('#'):
            continue
        cleaned = customer_text(unit, technical)
        if _METADATA_PROSE.search(cleaned) or len(re.findall(r'\b[A-Z][A-Za-z]{2,15}:\s', cleaned)) >= 2 \
                and re.search(r'\b(?:Project|Event|Tagline|Architecture|Document|Version|Status):', cleaned):
            continue                                   # document header metadata, not product content
        cleaned = _LABEL_PREFIX.sub('', cleaned)
        if not technical:
            cleaned = _LEAD_LABEL.sub('', cleaned)   # 'Dashboard: Displays ...' reads as 'Displays ...'
        raw_words = len(re.findall(r'\w+', unit))
        kept_words = len(re.findall(r'\w+', cleaned))
        if len(cleaned) < minimum or (raw_words and kept_words / raw_words < (0.35 if technical else 0.55)):
            continue
        if cleaned[-1] not in '.!?:':
            cleaned += '.'
        # The subject was often a code identifier ("`DashboardService` aggregates ..."): start properly.
        cleaned = cleaned[:1].upper() + cleaned[1:]
        if cleaned not in out:
            out.append(cleaned)
    return out


def _short(text: str, limit: int) -> str:
    text = (text or '').strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind('. '), cut.rfind('; '))
    return cut[:end + 1] if end > limit // 2 else cut.rsplit(' ', 1)[0].rstrip(',;:') + '…'


def clean_table(markdown: str, max_rows: int = 14) -> str:
    """A documentation table without version columns, code formatting or setup values."""
    rows = [r.strip() for r in (markdown or '').splitlines() if r.strip().startswith('|')]
    if len(rows) < 2:
        return ''
    cells = [[c.strip() for c in r.strip('|').split('|')] for r in rows]
    header = cells[0]
    drop = {i for i, h in enumerate(header) if re.search(r'version|path|file|port|env|variable', h, re.I)}
    out = []
    for n, row in enumerate(cells):
        if n == 1 and all(set(c) <= set(':- ') for c in row):
            out.append('| ' + ' | '.join('---' for i in range(len(header)) if i not in drop) + ' |')
            continue
        kept = [customer_text(c, technical=True).replace('|', '/') for i, c in enumerate(row) if i not in drop]
        if any(kept):
            out.append('| ' + ' | '.join(kept) + ' |')
    if len(out) < 3:
        return ''
    return '\n'.join(out[:max_rows + 2])


# --- 3b. Functional understanding ---------------------------------------------------------------

_TECH_CUES = ('server', 'entry point', 'entry &', 'gateway', 'security', 'authentication', 'auth ', 'auth context',
              'access control', 'login', 'routing', 'router', 'layout', 'context', 'helper', 'utilit', 'logging',
              'logger', 'middleware', 'infrastructure', 'database', 'persistence', 'cache', 'caching', 'queue',
              'worker', 'deployment', 'devops', 'websocket', 'streaming', 'sdk', 'bootstrap', 'cron',
              'scheduled job', 'multi-tenan', 'tenant', 'rbac', 'session', 'vector store', 'rag ', 'job tracking',
              'observability', 'monitoring', 'telemetry', 'migration', 'build tool', 'api layer', 'rest api',
              'encryption', 'platform foundation', 'governance', 'langgraph', 'orm ', 'storage layer', 'isolation',
              'state management', 'code-splitting', 'metering', 'quota')


def module_role(title: str) -> str:
    """'technical' when most parts of a module title name technical infrastructure, else 'functional'."""
    parts = [p.strip() for p in re.split(r',|&|\band\b|/', title or '') if p.strip()]
    if not parts:
        return 'functional'
    technical = sum(1 for p in parts if any(cue in f' {p.casefold()} ' for cue in _TECH_CUES))
    return 'technical' if technical * 2 >= len(parts) else 'functional'


@dataclass
class Capability:
    title: str
    description: str
    points: List[str]
    technical_points: List[str]
    role: str
    source: str
    catalog: bool = False
    verified: bool = False
    evidence_source: str = ''


@dataclass
class Workflow:
    title: str
    steps: List[str]
    source: str
    section: object = None


@dataclass
class Statement:
    text: str
    topic: str
    source: str


@dataclass
class Understanding:
    name: str
    full_name: str
    what_is: List[str]
    problems: List[str]
    capabilities: List[Capability]
    components: List[Capability]
    workflows: List[Workflow]
    industries: List[str]
    roles: List[str]
    limitations: List[str]
    use_cases: List[str]
    benefits: List[str]
    technology: List[Tuple[str, str, List[str]]]      # (group title, cleaned table, statements)
    architecture: List[Tuple[str, List[str]]]
    index: List[Statement]
    sources: List[str]
    has_documents: bool
    knowledge: object = None

    @property
    def all_capabilities(self) -> List[Capability]:
        return self.capabilities + self.components


def _overlap(a: str, b: str) -> float:
    wa = {w[:5] for w in re.findall(r'[a-z]{4,}', a.casefold())}
    wb = {w[:5] for w in re.findall(r'[a-z]{4,}', b.casefold())}
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def _section_statements(sections, limit=6, technical=False) -> List[str]:
    out: List[str] = []
    for s in sections:
        # A document's title section holds only its own opening text, not every chapter below it.
        text = s.body if s.kind == 'document' else s.full_text()
        for st in statements(text, technical):
            if all(_overlap(st, o) < 0.8 for o in out):
                out.append(st)
            if len(out) >= limit:
                return out
    return out


def _capability(item, evidence_by_title) -> Optional[Capability]:
    title = customer_text(item.title).strip(' .') or item.title
    if not title:
        return None
    points = statements(item.detail or item.summary)
    # Technical wording adds only what the customer wording left out, never a restated sentence.
    plain = {re.sub(r'\W+', '', p.casefold()) for p in points}
    tech = [p for p in statements(item.detail or item.summary, technical=True)
            if p not in points and re.sub(r'\W+', '', customer_text(p).casefold()) not in plain]
    ev = evidence_by_title.get(item.title)
    verified = ev is not None
    if not points and ev is not None:
        points = [customer_text(ev.excerpt)]
    description = _short(' '.join(points[:2]), 230) if points else ''
    return Capability(title=title, description=description, points=points, technical_points=tech,
                      role=module_role(title), source=item.document_title, catalog=item.document_title ==
                      _catalog_source(), verified=verified,
                      evidence_source=getattr(getattr(ev, 'document', None), 'title', '') or '')


def _catalog_source() -> str:
    from apps.products.product_chat import CATALOG_SOURCE
    return CATALOG_SOURCE


def understand(product, knowledge=None, evidence=None) -> Understanding:
    from apps.products.knowledge_structure import list_items, steps_of
    from apps.products.product_chat import module_groups, reviewed_evidence, short_name
    k = knowledge
    if k is None:
        from apps.products.knowledge_structure import product_knowledge
        k = product_knowledge(product)
    evidence = reviewed_evidence(product) if evidence is None else list(evidence)
    name = short_name(product.name)
    evidence_by_title = {ev.capability.name: ev for ev in evidence}

    description = customer_text(product.description or '')
    what_is = [description] if description else []
    for st in _section_statements(k.of_kind('document') + k.of_kind('overview'), limit=4):
        if len(what_is) >= 3:
            break
        if all(_overlap(st, w) < 0.6 for w in what_is):
            what_is.append(st)

    problems = [p.strip().rstrip('.') for p in (product.supported_problems or []) if isinstance(p, str) and p.strip()]
    for st in _section_statements(k.of_kind('problems'), limit=4):
        if len(problems) >= 6:
            break
        if all(_overlap(st, p) < 0.6 for p in problems):
            problems.append(st.rstrip('.'))

    capabilities, components = [], []
    for _, items in module_groups(k, product):
        for item in items:
            cap = _capability(item, evidence_by_title)
            if cap is None:
                continue
            if any(_overlap(cap.title, c.title) >= 0.8 and cap.role == c.role for c in capabilities + components):
                continue
            (components if cap.role == 'technical' else capabilities).append(cap)
    from apps.products.knowledge_structure import search_sections
    for cap in capabilities:
        if cap.catalog and not cap.points:
            # A catalog-only capability gets its description from the closest published section, if any.
            title_stems = {w[:5] for w in re.findall(r'[a-z]{4,}', cap.title.casefold())}
            candidates = [st for s in search_sections(k, cap.title, limit=3) for st in statements(s.full_text())
                          if len(st) > len(cap.title) + 30 and not st.casefold().startswith(name.casefold() + ' is')]
            scored = sorted(((len(title_stems & {w[:5] for w in re.findall(r'[a-z]{4,}', st.casefold())})
                              / max(1, len(title_stems)), -n, st) for n, st in enumerate(candidates)), reverse=True)
            if scored and scored[0][0] >= 0.5:
                cap.description = scored[0][2]
    if not capabilities:
        # No module list: documented feature sections become functional capabilities.
        for s in k.of_kind('features'):
            named = list_items(s.body)
            pairs = named or [(c.title, c.full_text()) for c in s.children if not c.excluded_reason]
            for title, text in pairs[:12]:
                pts = statements(text)
                title = customer_text(title).strip(' .')
                if title and module_role(title) == 'functional':
                    capabilities.append(Capability(title=title, description=_short(' '.join(pts[:2]), 230),
                                                   points=pts, technical_points=[], role='functional',
                                                   source=s.document_title))

    workflows = []
    for s in k.of_kind('workflow'):
        steps = [customer_text(st) for st in steps_of(s)]
        steps = [st for st in steps if len(st) > 3]
        if len(steps) >= 3:
            workflows.append(Workflow(title=customer_text(s.title) or s.title, steps=steps, source=s.document_title,
                                      section=s))

    industries = [i for i in (product.industries or []) if isinstance(i, str) and i.strip()]
    roles = _section_statements(k.of_kind('roles'), limit=4)
    limitations = _section_statements(k.of_kind('limitations'), limit=5)
    limitations += [customer_text(ev.limitations) for ev in evidence if (ev.limitations or '').strip()][:3]
    use_cases = _section_statements(k.of_kind('use_cases'), limit=5)
    benefits = _section_statements(k.of_kind('benefits'), limit=5)

    technology = []
    for s in k.of_kind('technology'):
        groups = [c for c in s.children if not c.excluded_reason] or [s]
        for g in groups:
            table = clean_table(g.body)
            sts = [] if table else statements(g.full_text(), technical=True, minimum=3)[:10]
            if table or sts:
                technology.append((customer_text(g.title, technical=True) or g.title, table, sts))
    architecture = [(customer_text(s.title, technical=True) or s.title, statements(s.full_text(), technical=True, minimum=10)[:8])
                    for s in k.of_kind('architecture')]
    architecture = [(t, sts) for t, sts in architecture if sts]

    index: List[Statement] = []
    for cap in capabilities + components:
        # Customer wording only; technical wording is shown when a capability's technical detail is asked for.
        for p in cap.points:
            index.append(Statement(f'{p}', cap.title, cap.source))
    for wf in workflows:
        for st in wf.steps:
            index.append(Statement(st, wf.title, wf.source))
    for s in k.sections:
        if s.kind in ('module', 'modules', 'excluded'):
            continue
        for st in statements(s.body):
            index.append(Statement(st, customer_text(s.title) or s.title, s.document_title))

    sources = sorted({t for _, t in k.documents} | {ev.document.title for ev in evidence})
    return Understanding(name=name, full_name=product.name, what_is=what_is, problems=problems,
                         capabilities=capabilities, components=components, workflows=workflows,
                         industries=industries, roles=roles, limitations=limitations, use_cases=use_cases,
                         benefits=benefits, technology=technology, architecture=architecture, index=index,
                         sources=sources, has_documents=bool(k.documents), knowledge=k)


def find_statements(u: Understanding, question: str, limit: int = 4) -> List[Statement]:
    """Statements that answer a specific question, by shared word stems (no provider call)."""
    stop = set('what does do the and for with this that how can are is it its of to in a an my me our your about '
               'you show tell explain please which there their have has will would could should product system '
               'result results happen happens after before when then use used using get'.split())
    wanted = {w[:5] for w in re.findall(r'[a-z]{3,}', (question or '').casefold()) if w not in stop}
    if not wanted:
        return []
    scored = []
    for n, st in enumerate(u.index):
        words = {w[:5] for w in re.findall(r'[a-z]{3,}', (st.text + ' ' + st.topic).casefold())}
        score = len(wanted & words)
        if score:
            scored.append((score, -n, st))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    best = scored[0][0] if scored else 0
    out, seen = [], set()
    for score, _, st in scored:
        if score < max(1, best - 1) or st.text in seen:
            continue
        seen.add(st.text)
        out.append(st)
        if len(out) >= limit:
            break
    return out


# --- 4-6. Planning, presentation and speech ------------------------------------------------------

@dataclass
class Plan:
    """What to say. ``blocks`` are (heading or '', markdown); ``spoken`` are plain sentences."""
    blocks: List[Tuple[str, str]] = field(default_factory=list)
    spoken: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    visual: Optional[dict] = None
    listed: List[str] = field(default_factory=list)
    last_module: str = ''
    next_module: str = ''


def _join_names(names: Sequence[str]) -> str:
    names = [n for n in names if n]
    if len(names) <= 1:
        return ''.join(names)
    return ', '.join(names[:-1]) + ' and ' + names[-1]


def _cap_line(cap: Capability, limit: int = 200) -> str:
    """One capability as a bullet: its first documented sentence, whole where it fits."""
    tag = ' _(verified)_' if cap.verified else ''
    options = cap.points[:4] or [cap.description]
    # The plainest documented sentence leads; developer wording stays for detailed and technical answers.
    first = min(enumerate(options), key=lambda x: (jargon_score(x[1]), x[0]))[1] if options else ''
    return f'- **{cap.title}**{tag} — {_short(first, limit)}' if first else f'- **{cap.title}**{tag}'


def _booth() -> str:
    from apps.products.product_chat import _booth_line
    return _booth_line()


def introduction_plan(u: Understanding) -> Plan:
    from apps.products.product_chat import workflow_visual
    plan = Plan()
    name = u.name
    if u.what_is:
        plan.blocks.append((f'What is {name}?', '\n\n'.join(_short(p, 420) for p in u.what_is[:2])))
        plan.spoken.append(_short(u.what_is[0], 300))
    if u.problems:
        plan.blocks.append(('What problems does it solve?', '\n'.join(f'- {p}' for p in u.problems[:5])))
        top = [p.rstrip('.') for p in u.problems[:3]]
        plan.spoken.append(f'It helps with problems such as {_join_names([t[0].lower() + t[1:] for t in top])}.')
    caps = u.capabilities
    if caps:
        shown = caps[:8]
        text = '\n'.join(_cap_line(c, 210) for c in shown)
        if len(caps) > len(shown):
            text += f'\n\n…and {len(caps) - len(shown)} more. Ask me to explain all of them.'
        heading = 'What can you do with it?'
        plan.blocks.append((heading, text))
        plan.listed = [c.title for c in caps]
        plan.spoken.append(f'With {name} you can work with {_join_names([c.title for c in caps[:4]])}'
                           + (f', among {len(caps)} documented capabilities.' if len(caps) > 4 else '.'))
    if u.workflows:
        wf = u.workflows[0]
        steps = wf.steps[:8]
        plan.blocks.append(('How does it work?', '\n'.join(f'{i}. {_short(s, 170)}' for i, s in enumerate(steps, 1))))
        plan.visual = workflow_visual(name, wf.section, steps) if wf.section is not None else None
        plan.spoken.append(f'The documented process runs in {len(steps)} steps, from {_step_label(steps[0])} '
                           f'to {_step_label(steps[-1])}.')
    who = []
    if u.industries:
        who.append(f'**Industries:** {", ".join(u.industries)}')
    if u.roles:
        who.append('**Users:** ' + ' '.join(_short(r, 220) for r in u.roles[:2]))
    if who:
        plan.blocks.append(('Who can use it?', '\n\n'.join(who)))
    if u.limitations:
        plan.blocks.append(('Good to know', '\n'.join(f'- {_short(x, 220)}' for x in u.limitations[:3])))
    explore = ['each capability in detail']
    if u.workflows:
        explore.append('the step-by-step workflow')
    if u.technology or u.architecture or u.components:
        explore.append('the architecture and technologies')
    explore.append('whether it fits your requirement')
    plan.blocks.append(('Explore further', f'This chat covers {name} only. Ask me about {_join_names(explore)}. '
                        f'Pricing, timelines and fit with your specific systems need confirmation from the '
                        f'CALDIM team{_booth()}.'))
    plan.spoken.append('Ask me about any capability, the workflow or the technology, and I will explain it.')
    if not u.has_documents:
        plan.blocks.append(('', f'Detailed {name} documentation has not been published yet, so I can share the '
                                f'catalog overview only. The CALDIM team can provide details{_booth()}.'))
    plan.sources = u.sources
    return plan


def _step_label(step: str) -> str:
    """'Edge Punch: An employee logs in…' -> 'Edge Punch'; short steps stay whole."""
    head = step.split(':', 1)[0].strip()
    label = head if ':' in step and 2 <= len(head) <= 60 else _short(step, 70)
    return label.rstrip('.')


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text and not text[:2].isupper() else text


def render(plan: Plan, greeting: str = '') -> str:
    parts = [greeting] if greeting else []
    for heading, body in plan.blocks:
        if not (body or '').strip():
            continue
        parts.append((f'### {heading}\n\n' if heading else '') + body.strip())
    return '\n\n'.join(parts)


def speech_for(plan: Plan, greeting: str = '', limit: int = 900) -> str:
    from apps.products.knowledge_structure import plain_text
    text = ' '.join(x for x in [greeting] + plan.spoken if x)
    text = plain_text(re.sub(r'_\(verified\)_', '', text))
    text = re.sub(r'\s+', ' ', text).strip()
    return _short(text, limit)


# --- 4. Response planning for follow-up questions --------------------------------------------------

_TECHNICAL_CUES = ('technical', 'implementation', 'backend', 'back-end', 'frontend', 'front-end', 'under the hood',
                   'how is it built', 'built with', 'code', 'developer', 'server', 'infrastructure')
_COMPONENT_CUES = ('technical module', 'technical component', 'backend module', 'frontend module', 'components',
                   'behind the scenes')
_AFTER = re.compile(r'\bwhat happens\b|\bhappens (?:after|next)\b|\bafter (?:the |an? )?(\w+)|\bnext step\b|\bthen what\b')
_SENSITIVE_ASK = re.compile(r'\b(?:password|passwords|passcode|credential|credentials|login details|log-?in id|'
                            r'username|user name|api key|secret|token|connection string|admin account|'
                            r'environment variable|\.env)\b')
_YES_NO = re.compile(r'^\s*(?:can|could|does|do|is|are|will|would)\b', re.I)


def _unavailable(u: Understanding, what: str) -> str:
    return (f'The published {u.name} documentation does not describe {what}, so I will not guess. '
            f'The CALDIM team can confirm it for your requirement{_booth()}.')


def _workflow_for(u: Understanding, question: str) -> Optional[Workflow]:
    if not u.workflows:
        return None
    scored = [(len({w[:5] for w in re.findall(r'[a-z]{4,}', question.casefold())} &
                   {w[:5] for w in re.findall(r'[a-z]{4,}', (wf.title + ' ' + ' '.join(wf.steps)).casefold())}), -n, wf)
              for n, wf in enumerate(u.workflows)]
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return scored[0][2]


def _statement_block(found: List[Statement]) -> str:
    return '\n'.join(f'- **{st.topic}:** {st.text}' if st.topic and st.topic.casefold() not in st.text.casefold()[:60]
                     else f'- {st.text}' for st in found)


def plan_answer(product, u: Understanding, question: str, context=None, evidence=()) -> Tuple[Plan, str]:
    from apps.products.product_chat import (_DETAIL_CUES, _VISUAL_CUES, components_visual, question_topic,
                                            referenced_module, workflow_visual)
    plan = Plan()
    context = dict(context or {})
    low = ' ' + (question or '').casefold() + ' '
    detailed = any(c in low for c in _DETAIL_CUES)
    technical = any(c in low for c in _TECHNICAL_CUES)
    wants_visual = any(c in low for c in _VISUAL_CUES)
    topic = question_topic(question)
    if any(c in low for c in _COMPONENT_CUES):
        topic = 'components'
    elif _AFTER.search(low) and topic in ('general', 'workflow', 'overview', 'io', 'modules'):
        topic = 'after'
    elif re.search(r'\bexample|\bin practice\b|\breal[- ]world\b', low):
        topic = 'use_cases'
    elif re.search(r'\bwho (?:can|should|would) use\b|\bwho is it for\b|\btarget (?:users|customers)\b', low):
        topic = 'roles'
    name = u.name
    caps = u.capabilities or u.components
    plan.listed = list(context.get('listed_modules') or [])
    plan.last_module = context.get('last_module', '')
    used_sources = set()

    target = None
    if topic not in ('financial', 'compare', 'components'):
        target = referenced_module(question, u.all_capabilities, context)
        if target is not None and topic in ('workflow', 'technology', 'architecture', 'integration', 'after') \
                and not re.search(r'\b(module|component|feature|capability|one|tool)\b', low):
            target = None
    if target is None and topic == 'use_cases' and context.get('last_module'):
        target_for_example = next((c for c in u.all_capabilities if c.title == context['last_module']), None)
    else:
        target_for_example = None

    if _SENSITIVE_ASK.search(low):
        plan.blocks.append(('', f'I can\'t share passwords, credentials, keys or system access details. If you would '
                                f'like a hands-on demonstration of {name}, the CALDIM team can arrange one{_booth()}.'))
        plan.spoken.append(plan.blocks[-1][1])
        topic = 'restricted'
    elif topic == 'financial':
        plan.blocks.append(('', f'Pricing, implementation timelines and financial returns for {name} are not part of '
                                'the published product documentation, so I will not estimate them. CALDIM\'s team can '
                                f'prepare them for your specific scope{_booth()}.'))
        plan.spoken.append(plan.blocks[-1][1])
    elif target is not None:
        cap = target
        points = cap.points if (detailed or len(cap.points) <= 5) else cap.points[:5]
        body = []
        if points:
            body.append(points[0])
            if len(points) > 1:
                body.append('\n'.join(f'- {p}' for p in points[1:]))
        elif cap.catalog:
            from apps.products.knowledge_structure import search_sections
            body.append(f'{cap.title} is listed as a {name} capability in the CALDIM product catalog.')
            related = []
            for s in search_sections(u.knowledge, cap.title, limit=3):
                for child in [s] + [c for c in s.children if not c.excluded_reason]:
                    if _overlap(cap.title, child.title) >= 0.4 or child is s:
                        related += [Statement(t, customer_text(child.title) or child.title, child.document_title)
                                    for t in statements(child.body)[:3]]
            related = [r for n, r in enumerate(related) if r.text not in {x.text for x in related[:n]}][:5] \
                or find_statements(u, cap.title, limit=3)
            if related:
                body.append('Here is what the documentation describes about it:\n' + _statement_block(related))
                used_sources |= {s.source for s in related}
            else:
                body.append(f'Its detailed description is not yet part of the published documentation; the CALDIM '
                            f'team can explain it{_booth()}.')
        plan.blocks.append((cap.title, '\n\n'.join(body)))
        if (technical or detailed) and cap.technical_points:
            plan.blocks.append(('Technical detail', '\n'.join(f'- {p}' for p in cap.technical_points[:8])))
        elif cap.technical_points:
            plan.blocks.append(('', '_Ask for the technical detail if you would like to know how it is built._'))
        fits = [wf.title for wf in u.workflows if _overlap(cap.title, ' '.join(wf.steps)) >= 0.5][:2]
        if fits:
            plan.blocks.append(('', f'It takes part in the documented **{_join_names(fits)}** process.'))
        if not cap.catalog:
            used_sources.add(cap.source)
        used_sources.add(cap.evidence_source)
        plan.last_module = cap.title
        order = u.capabilities if cap in u.capabilities else u.components
        pos = order.index(cap)
        if pos + 1 < len(order):
            plan.next_module = order[pos + 1].title
        plan.spoken.append(f'{cap.title}. ' + ' '.join(cap.points[:2] or [b for b in body[:1]]))
    elif topic in ('modules', 'compare') and caps:
        functional = u.capabilities or u.components
        catalog = all(c.catalog for c in functional)
        what = 'capabilities' if not catalog else 'modules'
        lead = (f'The {name} product catalog lists {len(functional)} {what}.' if catalog else
                f'The {name} documentation describes {len(functional)} functional {what}.')
        if topic == 'compare':
            rows = '\n'.join(f'| {c.title} | {_short(c.description, 170).replace("|", "/") or "—"} |' for c in functional)
            plan.blocks.append(('', lead + '\n\n| Capability | What it does |\n| --- | --- |\n' + rows))
        elif detailed:
            plan.blocks.append(('', lead))
            for n, c in enumerate(functional, 1):
                text = '\n'.join(f'- {p}' for p in c.points[:6]) or '_Described in the catalog by name only._'
                plan.blocks.append((f'{n}. {c.title}', text))
        else:
            plan.blocks.append(('', lead + '\n\n' + '\n'.join(
                f'{n}. **{c.title}**' + (f' — {_short(c.description, 180)}' if c.description else '')
                for n, c in enumerate(functional, 1))))
        if u.capabilities and u.components:
            plan.blocks.append(('', f'Behind the scenes, the documentation also describes {len(u.components)} technical '
                                    f'components such as {_join_names([c.title for c in u.components[:3]])}. Ask about '
                                    'the architecture if you would like those explained.'))
        plan.blocks.append(('', 'Ask about any of them by name or number, for example "explain the second one".'))
        plan.listed = [c.title for c in functional]
        used_sources |= {c.source for c in functional if not c.catalog}
        used_sources |= {c.evidence_source for c in functional}
        plan.spoken.append(lead + ' They are ' + _join_names([c.title for c in functional[:6]]) +
                           ('.' if len(functional) <= 6 else ', and more.'))
    elif topic == 'components':
        if u.components:
            plan.blocks.append(('', f'These are the technical components described in the {name} documentation:'))
            plan.blocks.append(('', '\n'.join(_cap_line(c, 220) if c.description else
                                              f'- **{c.title}** — ' + _short(' '.join(c.technical_points[:2]), 220)
                                              for c in u.components)))
            plan.listed = [c.title for c in u.components]
            used_sources |= {c.source for c in u.components}
            plan.spoken.append(f'The documentation describes {len(u.components)} technical components, including '
                               f'{_join_names([c.title for c in u.components[:4]])}.')
        else:
            plan.blocks.append(('', _unavailable(u, 'separate technical components')))
    elif topic in ('workflow', 'after'):
        wf = _workflow_for(u, question)
        if wf is not None:
            steps = wf.steps
            start = 0
            if topic == 'after':
                m = re.search(r'\bafter (?:the |an? )?(\w+)', low)
                key = (m.group(1) or '') if m else ''
                hit = next((i for i, st in enumerate(steps) if key and key[:5] in st.casefold()), None)
                if hit is not None and hit + 1 < len(steps):
                    start = hit + 1
                    plan.blocks.append(('', f'After {_lower_first(_short(steps[hit], 120)).rstrip(".")}, the documented '
                                            f'{wf.title} continues like this:'))
            if not plan.blocks:
                plan.blocks.append((wf.title, ''))
            plan.blocks.append(('', '\n'.join(f'{i}. {_short(s, 260 if detailed else 190)}'
                                              for i, s in enumerate(steps[start:], start + 1))))
            plan.visual = workflow_visual(name, wf.section, steps) if wf.section is not None else None
            others = [w.title for w in u.workflows if w is not wf][:4]
            if others:
                plan.blocks.append(('', f'Other documented processes: {_join_names(others)}.'))
            used_sources.add(wf.source)
            plan.spoken.append(f'The {wf.title} runs in {len(steps)} steps: ' +
                               ', then '.join(_step_label(st) for st in steps[start:start + 6]) +
                               ('.' if len(steps) - start <= 6 else ', and so on, as shown on screen.'))
        else:
            from apps.products.product_chat import rank_evidence
            verified = rank_evidence(list(evidence or ()), question, 'workflow', limit=2)
            found = find_statements(u, question)
            if verified:
                plan.blocks.append(('', 'Here is how it works, as verified against reviewed CALDIM documentation:\n\n' +
                                    '\n'.join(f'- **{ev.capability.name}** _(verified)_: {customer_text(ev.excerpt)}'
                                              for ev in verified)))
                used_sources |= {ev.document.title for ev in verified}
                plan.spoken.append(' '.join(customer_text(ev.excerpt) for ev in verified[:1]))
            elif found:
                plan.blocks.append(('', f'The {name} documentation does not set out a step-by-step workflow, but it '
                                        'describes this:\n\n' + _statement_block(found)))
                used_sources |= {s.source for s in found}
                plan.spoken.append(' '.join(s.text for s in found[:2]))
            else:
                plan.blocks.append(('', _unavailable(u, 'a step-by-step workflow')))
    elif topic in ('architecture', 'technology'):
        if topic == 'architecture':
            layers = [t for t, _, _ in u.technology]
            if layers or u.components:
                plan.blocks.append(('', f'The {name} documentation describes '
                                        + (f'{len(layers)} technology layers ({_join_names(layers[:5])})' if layers else '')
                                        + (' and ' if layers and u.components else '')
                                        + (f'{len(u.components)} technical components' if u.components else '')
                                        + '. Here is how they are described:'))
            for title, sts in u.architecture[:2]:
                plan.blocks.append((title, '\n'.join(f'- {s}' for s in sts[:8 if detailed else 5])))
            if u.components:
                plan.blocks.append(('Technical components', '\n'.join(
                    f'- **{c.title}** — ' + _short(' '.join((c.points or c.technical_points)[:2]), 200)
                    for c in u.components)))
            if u.technology:
                plan.blocks.append(('Technology layers', '\n'.join(
                    f'- **{t}** — {_layer_summary(table, s)}' for t, table, s in u.technology)))
            plan.visual = _layers_visual(name, u)
        else:
            for title, table, sts in u.technology[:6 if detailed else 4]:
                plan.blocks.append((title, table or '\n'.join(f'- {s}' for s in sts)))
            if wants_visual:
                plan.visual = _layers_visual(name, u)
        if plan.blocks:
            used_sources |= {s.document_title for s in u.knowledge.of_kind('technology') + u.knowledge.of_kind('architecture')}
            used_sources |= {c.source for c in u.components}
            groups = [t for t, _, _ in u.technology]
            plan.spoken.append(f'The {name} documentation describes its ' +
                               ('architecture' if topic == 'architecture' else 'technology stack') +
                               (f' in {len(groups)} parts: {_join_names(groups[:5])}.' if groups else '.') +
                               (f' Technical components include {_join_names([c.title for c in u.components[:3]])}.'
                                if u.components else ''))
        else:
            plan.blocks.append(('', _unavailable(u, 'the system architecture' if topic == 'architecture'
                                                 else 'the technology stack')))
    elif topic == 'use_cases':
        if u.use_cases:
            plan.blocks.append(('Documented examples', '\n'.join(f'- {s}' for s in u.use_cases)))
            plan.blocks.append(('', '_These are examples described in CALDIM documentation, not named customer '
                                    'implementations._'))
            plan.spoken.append(' '.join(u.use_cases[:2]))
        elif target_for_example is not None and target_for_example.points:
            cap = target_for_example
            plan.blocks.append(('', f'The documentation does not include a worked customer example, but this is what '
                                    f'**{cap.title}** does in practice, as documented:\n\n' +
                                    '\n'.join(f'- {p}' for p in cap.points[:6])))
            plan.last_module = cap.title
            used_sources.add(cap.source)
            plan.spoken.append(f'In practice, {cap.title} ' + _lower_first(cap.points[0]))
        else:
            plan.blocks.append(('', _unavailable(u, 'worked customer examples')))
    elif topic == 'limitations':
        if u.limitations:
            plan.blocks.append(('Documented limitations', '\n'.join(f'- {s}' for s in u.limitations)))
            plan.spoken.append(' '.join(u.limitations[:2]))
        else:
            plan.blocks.append(('', _unavailable(u, 'specific limitations')))
    elif topic == 'benefits' and u.benefits:
        plan.blocks.append(('Business benefits', '\n'.join(f'- {s}' for s in u.benefits)))
        plan.spoken.append(' '.join(u.benefits[:2]))
    elif topic == 'roles':
        parts = []
        if u.industries:
            parts.append(f'**Industries:** {", ".join(u.industries)}')
        if u.roles:
            parts.append('\n'.join(f'- {r}' for r in u.roles))
        plan.blocks.append(('Who can use it?', '\n\n'.join(parts) if parts else _unavailable(u, 'user roles')))
        plan.spoken.append(f'{name} is aimed at ' + (', '.join(u.industries) if u.industries else 'the users described '
                                                    'in its documentation') + '.')
    elif topic == 'suitability':
        plan.blocks.append(('', f'To judge whether {name} fits, I need to understand your situation: which process you '
                                'want to improve, the volumes involved, and which systems you use today.'))
        if u.problems:
            plan.blocks.append(('', f'{name} is designed for problems such as:\n' +
                                '\n'.join(f'- {p}' for p in u.problems[:5])))
        found = find_statements(u, question, limit=3)
        if found:
            plan.blocks.append(('', 'From what you described, these documented points look relevant:\n' +
                                _statement_block(found)))
            used_sources |= {s.source for s in found}
        plan.blocks.append(('', f'A final fit assessment needs CALDIM\'s team{_booth()}.'))
        plan.spoken.append(plan.blocks[0][1])
    elif topic == 'overview' or not find_statements(u, question):
        if topic != 'overview' and topic not in ('general',):
            what = {'integration': 'integrations with other systems', 'io': 'that', 'reports': 'reports or analytics',
                    'benefits': 'business benefits'}.get(topic, 'that')
            plan.blocks.append(('', _unavailable(u, what)))
        elif topic == 'overview' or not question.strip():
            intro = introduction_plan(u)
            keep = [b for b in intro.blocks if b[0] in (f'What is {name}?', 'What problems does it solve?')]
            plan.blocks.extend(keep)
            if u.capabilities:
                plan.blocks.append(('Main capabilities', '\n'.join(_cap_line(c, 160) for c in u.capabilities[:5])))
                plan.listed = [c.title for c in u.capabilities]
            plan.spoken.extend(intro.spoken[:3])
        else:
            plan.blocks.append(('', _unavailable(u, 'that specific point')))
        if topic == 'integration':
            plan.blocks.append(('', f'Whether {name} can connect to your specific systems needs a feasibility review by '
                                    'CALDIM engineering; tell me which systems you use and the team can assess them.'))
        if not plan.spoken:
            plan.spoken.append(plan.blocks[0][1])
    else:
        found = find_statements(u, question, limit=5)
        lead = (f'Yes. The {name} documentation describes this:' if _YES_NO.match(question or '')
                else f'Here is what the {name} documentation says:')
        plan.blocks.append(('', lead + '\n\n' + _statement_block(found)))
        used_sources |= {s.source for s in found}
        if topic == 'integration':
            plan.blocks.append(('', f'Whether {name} can connect to your specific systems needs a feasibility review by '
                                    'CALDIM engineering; tell me which systems you use and the team can assess them.'))
        plan.spoken.append(lead + ' ' + ' '.join(s.text for s in found[:2]))
    if not u.has_documents and topic != 'financial':
        plan.blocks.append(('', f'Detailed {name} documentation has not been published yet, so I can only share the '
                                f'catalog overview. The CALDIM team can provide details{_booth()}.'))
    plan.sources = sorted(s for s in used_sources if s and s != _catalog_source())
    return plan, topic


def _layer_summary(table: str, sts: List[str]) -> str:
    """'React, react-router-dom, Material UI …' from a cleaned technology table, or its first statement."""
    if table:
        rows = [[c.strip() for c in r.strip('|').split('|')] for r in table.splitlines()[2:]]
        named = []
        for row in rows:
            if len(row) > 1 and row[1]:
                named.extend(x.strip() for x in re.split(r',', row[1]) if x.strip())
        if named:
            return _short(', '.join(dict.fromkeys(named[:8])), 200) + ('…' if len(named) > 8 else '')
    return _short(' '.join(sts[:1]), 180) if sts else 'as listed in the documentation'


def _layers_visual(name: str, u: Understanding) -> Optional[dict]:
    """Documented technology groups and the categories they list. Connections are not drawn."""
    from apps.products.product_chat import _mermaid_label
    blocks = []
    for n, (title, table, sts) in enumerate(u.technology[:5], 1):
        rows = [r for r in table.splitlines()[2:]] if table else []
        names = [_mermaid_label(r.strip('|').split('|')[0], 36) for r in rows][:7]
        names = [x for x in names if x] or [_mermaid_label(s, 36) for s in sts[:5]]
        if not names:
            continue
        inner = '\n'.join(f'    L{n}C{i}["{label}"]' for i, label in enumerate(names, 1))
        blocks.append(f'  subgraph L{n}["{_mermaid_label(title, 36)}"]\n{inner}\n  end')
    if len(blocks) < 2 and u.components:
        inner = '\n'.join(f'    TC{i}["{_mermaid_label(c.title, 40)}"]' for i, c in enumerate(u.components[:8], 1))
        blocks.append(f'  subgraph TC["Technical components"]\n{inner}\n  end')
    if len(blocks) < 2:
        return None
    return {
        'should_generate': True, 'type': 'architecture', 'format': 'mermaid',
        'title': f'{name}: documented architecture', 'subtitle': 'Layers and components as documented',
        'description': 'Layers and components named in the product documentation. Connections between them are not '
                       'drawn because the documentation does not specify them.',
        'mermaid_code': 'flowchart TB\n' + '\n'.join(blocks), 'evidence_badge': 'From CALDIM product documentation',
        'is_verified': False, 'key_takeaways': [], 'follow_up_questions': [], 'metrics': [],
    }


def safe_reply(text: str) -> str:
    """Last line of defence: no line with credential-like values reaches a visitor."""
    from apps.products.knowledge_structure import sensitive_text
    return '\n'.join(line for line in (text or '').splitlines() if not sensitive_text(line))
