"""Speech vocabulary: published catalog names, administrator aliases and business terms.

One source for the Groq transcription prompt, browser phrase biasing and the browser's
transcript correction. Everything is read from the database on each use, so catalog and
administrator changes apply without a restart. Only published (approved, active) products
are ever included. Nothing here calls a language model or any external service.
"""
import re
from django.conf import settings

from apps.products.models import Product
from apps.products.product_chat import short_name
from .models import SpeechVocabularyTerm

# Whisper reads at most 224 prompt tokens. No Whisper tokenizer is installed, so the
# budget is checked with a deliberately high estimate and kept below the limit.
PROMPT_TOKEN_BUDGET = 200
MAX_TERMS = 40
ECHO_MIN_WORDS = 8


def estimate_tokens(text):
    """Upper-leaning token estimate: 3 ASCII characters per token, 1 per non-ASCII byte."""
    total = 0
    for run in re.findall(r'[A-Za-z0-9]+|[^\sA-Za-z0-9]', text):
        if run.isascii():
            total += -(-len(run) // 3)
        else:
            total += len(run.encode('utf-8'))
    return total


def _key(value):
    return re.sub(r'[\W_]+', '', (value or '').casefold())


def _published():
    return list(Product.objects.filter(status='approved', is_active=True).prefetch_related('capabilities'))


def _product_text(product):
    parts = [product.name, product.category, product.tagline, product.description]
    parts += [str(p) for p in (product.supported_problems or [])]
    for cap in product.capabilities.all():
        if cap.is_active:
            parts += [cap.name, cap.description]
    return ' '.join(p for p in parts if p).casefold()


def _context(conversation, products):
    """(scoped product or None, products named in recent turns, recent visitor text)."""
    if conversation is None:
        return None, [], ''
    scope = next((p for p in products if p.id == conversation.product_id), None)
    recent = list(conversation.messages.filter(role='user').order_by('-created_at')
                  .values_list('content', flat=True)[:4])
    text = ' '.join(recent).casefold()
    compact = _key(text)
    mentioned = [p for p in products if p is not scope and _key(short_name(p.name)) in compact]
    return scope, mentioned, text


def build_vocabulary(conversation=None, language='auto'):
    products = _published()
    scope, mentioned, recent = _context(conversation, products)
    ordered = ([scope] if scope else []) + mentioned
    ordered += [p for p in products if p not in ordered]
    company = settings.VOICE_COMPANY_NAME.strip()

    rows = list(SpeechVocabularyTerm.objects.filter(enabled=True, is_active=True))
    if language != 'auto':
        rows = [r for r in rows if r.language in ('any', language)]

    by_key = {}
    for product in products:
        for name in (product.name, short_name(product.name)):
            by_key[_key(name)] = product

    corrections = {}

    def entry(canonical, kind, in_scope=False):
        return corrections.setdefault(_key(canonical), {
            'canonical': canonical, 'kind': kind, 'in_scope': in_scope,
            'aliases': [], 'alternatives': [], 'ordinary_cues': []})

    if company:
        entry(company, 'company', in_scope=True)
    for product in ordered:
        entry(short_name(product.name), 'product', in_scope=product is scope)

    admin_terms = []  # (row, linked published product or None)
    for row in rows:
        if row.kind == 'term':
            linked = by_key.get(_key(row.product_name)) if row.product_name else None
            if row.product_name and linked is None:
                continue  # belongs to an unpublished or renamed product
            admin_terms.append((row, linked))
            if not (row.aliases or row.alternatives):
                continue
            target = entry(row.canonical, 'term', in_scope=linked is not None and linked is scope)
        elif row.kind == 'company':
            if _key(row.canonical) != _key(company):
                continue
            target = corrections[_key(company)]
        else:
            product = by_key.get(_key(row.canonical))
            if product is None:
                continue  # never expose a name the public catalog does not publish
            target = corrections[_key(short_name(product.name))]
        for field in ('aliases', 'alternatives', 'ordinary_cues'):
            target[field] += [v for v in getattr(row, field) if v not in target[field]]

    focus = [scope] if scope else mentioned
    focus_text = ' '.join(_product_text(p) for p in focus)

    def rank(item):
        row, linked = item
        word = row.canonical.casefold()
        if linked is not None:
            return 0 if linked in focus else 3
        if word in recent:
            return 0
        return 1 if word in focus_text else 2

    terms = []
    if scope:
        terms += [scope.category] + [c.name for c in scope.capabilities.all() if c.is_active]
    terms += [row.canonical for row, linked in sorted(admin_terms, key=rank) if rank((row, linked)) < 2]
    for product in mentioned:
        terms += [product.category] + [c.name for c in product.capabilities.all() if c.is_active]
    terms += [row.canonical for row, linked in sorted(admin_terms, key=rank) if rank((row, linked)) == 2]
    if not scope:
        terms += [p.category for p in ordered]

    seen = set()
    unique = []
    for term in terms:
        term = (term or '').strip()
        if term and _key(term) and _key(term) not in seen and _key(term) not in corrections:
            seen.add(_key(term))
            unique.append(term)

    names = [c['canonical'] for c in corrections.values() if c['kind'] != 'term']
    native = [row.canonical for row, _ in admin_terms if row.language == language and language not in ('auto', 'en')]
    return {'company': company, 'names': names, 'terms': unique[:MAX_TERMS], 'native_terms': native,
            'corrections': list(corrections.values())}


def _safe_context(previous_text):
    """Tail of the words already confirmed in this recording, without contacts or numbers."""
    words = [w for w in str(previous_text or '')[-400:].split()
             if '@' not in w and '://' not in w and not any(ch.isdigit() for ch in w)]
    return ' '.join(words[-12:])


def build_prompt(vocabulary, language='auto', previous_text=''):
    """Spelling context for Whisper: a short comma list, never an instruction."""
    words = list(vocabulary['names'])
    if language in ('auto', 'en'):
        words += vocabulary['terms']
    else:
        # An English word list could pull other languages towards English output.
        words += vocabulary['native_terms']
    context = _safe_context(previous_text)
    budget = PROMPT_TOKEN_BUDGET - estimate_tokens(context)
    chosen = []
    for word in words:
        cost = estimate_tokens(word + ', ')
        if cost > budget:
            break
        chosen.append(word)
        budget -= cost
    prompt = ', '.join(chosen)
    if context:
        prompt = f'{prompt}. {context}' if prompt else context
    return prompt


def is_prompt_echo(text, prompt):
    """Whisper can repeat its prompt on unclear audio; a long verbatim run is not speech."""
    said = re.findall(r'\w+', (text or '').casefold())
    listed = ' ' + ' '.join(re.findall(r'\w+', (prompt or '').split('. ')[0].casefold())) + ' '
    return len(said) >= ECHO_MIN_WORDS and f" {' '.join(said)} " in listed


def phrases(vocabulary):
    """Browser contextual biasing: names first, strongest for the active scope."""
    out = [{'phrase': c['canonical'], 'boost': 5.0 if c['in_scope'] else 3.0}
           for c in vocabulary['corrections'] if c['kind'] != 'term']
    out += [{'phrase': t, 'boost': 2.0} for t in vocabulary['terms'][:20]]
    return out
