"""STG-02B: controlled narrative boundary for customer-visible generated text.

Design (deliberately conservative):

* Product-specific statements may only come from the controlled product
  renderer (`render_product_consultation`) or the validated product section of
  a report, both of which are built from approved evidence records.
* Every other customer-visible text unit (reply, follow-up chips, roadmap,
  diagrams, visual text, nested context metadata, titles, report prose) is a
  *general guidance* channel. It must not carry statements about CALDIM
  offerings at all.
* Evidence isolation (structural, not lexical): product documentation is put
  in the prompt only on the product route (`generate_staged_turn`), so a
  general reply has no product material to paraphrase.
* Evidence overlap (content, not names): a unit restating documented product
  text is treated as a product statement even if it names nothing.
* Detection is a fail-closed trigger, not a proof of semantic correctness:
  any reference to a known product name, a CAL-prefixed brand token, the
  company name outside fixed referral phrases, or a first-person offering
  ("our platform", "we offer") marks the unit as unsafe. Unsafe units are not
  rewritten or name-stripped; they are discarded and replaced with fixed
  controlled text. Reply text is preserved only for the reference-free prefix
  that precedes the first offering reference, so a later sentence cannot rely
  on an earlier claim by pronoun.

Residual risk (documented in the tracker): a provider could describe a
capability without naming any product, company or first-person offering.
Such text carries no product attribution and is presented as unverified
general guidance (`is_verified` False), never as a product claim.
"""
import re

# Fixed referral/identity phrases that are not product capability claims.
_ALLOWED_COMPANY_PHRASES = re.compile(
    r"\b(?:CAL\s+SmartAssist|CALDIM(?:'s)?\s+(?:IntelliSolve\s+AI|engineering(?:\s+team)?|solutions?\s+lead|team|consultants?))\b"
    # Disclaimers that point away from product claims (negated or restrictive context only).
    r"|\b(?:not|separate\s+from|independent\s+of|only\s+from)\b[^.\n]{0,60}?"
    r"\bCALDIM(?:'s)?\s+(?:verified\s+|approved\s+)?products?\s+(?:claims|documentation|evidence|knowledge\s+base)\b",
    flags=re.IGNORECASE,
)
_COMPANY = re.compile(r'\bcaldim\b', flags=re.IGNORECASE)
# Invented or real CAL-prefixed brand tokens (CALTIMS, CALems, CALBUY, Cal Cart, CAL Logistics).
_CAL_BRAND = re.compile(r'\bCAL[A-Z][A-Za-z]*\b|\bCAL(?=\s+[A-Z])|\bCal\s+[A-Z][a-z]+|\bCal[A-Z][A-Za-z]*\b')
_FIRST_PERSON_OFFERING = re.compile(
    r"\bour\s+(?:own\s+)?(?:[\w-]+\s+){0,2}(?:products?|platforms?|software|suites?|modules?|solutions?|tools?|systems?|offerings?)\b"
    r"|\bwe\s+(?:offer|provide|sell|license|licence|have\s+built|developed|ship)\b",
    flags=re.IGNORECASE,
)
# Structural keys: enum/identifier values, never rendered as prose.
STRUCTURAL_KEYS = frozenset({
    'intent', 'orchestration_intent', 'domain', 'knowledge_sources', 'stage', 'is_verified',
    'visitor_intent', 'visitor_category', 'follow_up_offer_state', 'visualization_status',
    'narrative_grounding', 'is_error', 'can_retry', 'product_fit',
})
# Grounded by visual_comparison_planning with the same detector, at commit time.
DELEGATED_KEYS = frozenset({'diagram', 'visual_representation', 'cost_comparison'})

CONTROLLED_PRODUCT_NOTE = (
    'Product-specific information is provided only from approved CALDIM product evidence. '
    'Ask about a specific product to receive a reviewed product consultation.'
)
CONTROLLED_GENERAL_GUIDANCE = (
    'To assess the operational requirement, map the current workflow, identify its constraints, '
    'and agree on the required outcomes with the people who use it. A practical approach is to '
    'review process changes, data capture, integration needs and a phased implementation plan.'
)


_STOPWORDS = frozenset('''about above after again against also among and any are because been before being
below between both but can could does doing down during each few from further have having here into its itself
just more most other over same should some such than that their them then there these they this those through
under until very what when where which while with within would your'''.split())


def _content_sequence(text):
    return [t for t in re.findall(r'[a-z0-9]{4,}', (text or '').casefold()) if t not in _STOPWORDS]


def _content_tokens(text):
    return set(_content_sequence(text))


def _content_pairs(text):
    seq = _content_sequence(text)
    return set(zip(seq, seq[1:]))


def product_evidence_texts(approved_catalog=()):
    """Product material of any review status: approved catalog evidence, every capability record and
    every product description/tagline. Restating unapproved material is no safer than approved."""
    from apps.products.models import Product, ProductCapability
    texts = [c.description for p in approved_catalog for c in getattr(p, 'capabilities', ())]
    texts.extend(ProductCapability.objects.values_list('description', flat=True))
    for description, tagline in Product.objects.values_list('description', 'tagline'):
        texts.extend([description, tagline])
    return tuple(t for t in texts if isinstance(t, str) and t.strip())


class OfferingReferenceDetector:
    # A unit restating product documentation is treated as a product statement
    # even when it names nothing: it shares at least MIN_SHARED content words,
    # covers at least MIN_COVERAGE of one documented text's content words, and
    # repeats at least MIN_PHRASES of that text's adjacent content-word pairs.
    # The phrase test keeps generic domain vocabulary (e.g. "overtime",
    # "payroll", "shift") from matching short keyword-style descriptions.
    MIN_SHARED = 4
    MIN_COVERAGE = 0.6
    MIN_PHRASES = 2

    def __init__(self, product_names=(), evidence_texts=()):
        self._evidence = tuple((_content_tokens(t), _content_pairs(t)) for t in evidence_texts
                               if len(_content_tokens(t)) >= self.MIN_SHARED)
        terms = set()
        for name in product_names:
            if not isinstance(name, str) or not name.strip():
                continue
            terms.add(name.strip().casefold())
            base = name.split(' (', 1)[0].strip()
            if len(base) >= 3:
                terms.add(base.casefold())
        self._names = tuple(sorted(terms, key=len, reverse=True))
        self._name_pattern = (re.compile('|'.join(rf'(?<!\w){re.escape(t)}(?!\w)' for t in self._names),
                                         flags=re.IGNORECASE) if self._names else None)

    def restates_evidence(self, text) -> bool:
        tokens = _content_tokens(text)
        pairs = None
        for evidence, evidence_pairs in self._evidence:
            shared = len(tokens & evidence)
            if shared >= self.MIN_SHARED and shared / len(evidence) >= self.MIN_COVERAGE:
                pairs = _content_pairs(text) if pairs is None else pairs
                if len(pairs & evidence_pairs) >= self.MIN_PHRASES:
                    return True
        return False

    def references(self, text) -> bool:
        if not isinstance(text, str) or not text.strip():
            return False
        if self._name_pattern and self._name_pattern.search(text):
            return True
        if self._evidence and self.restates_evidence(text):
            return True
        neutral = _ALLOWED_COMPANY_PHRASES.sub(' ', text)
        return bool(_COMPANY.search(neutral) or _CAL_BRAND.search(neutral)
                    or _FIRST_PERSON_OFFERING.search(neutral))

    def references_any(self, value) -> bool:
        if isinstance(value, str):
            return self.references(value)
        if isinstance(value, dict):
            return any(self.references(str(k)) or self.references_any(v) for k, v in value.items())
        if isinstance(value, (list, tuple)):
            return any(self.references_any(v) for v in value)
        return False


def _split_units(reply):
    return [part for part in re.split(r'\n\s*\n', reply or '') if part.strip()]


def _safe_reply_prefix(reply, detector):
    """Reference-free paragraphs before the first offering reference.

    Inside a paragraph the same rule applies line by line, so a referencing
    bullet ends the preserved text instead of being stripped out of it.
    """
    kept = []
    for paragraph in _split_units(reply):
        if not detector.references(paragraph):
            kept.append(paragraph)
            continue
        lines = []
        for line in paragraph.splitlines():
            if detector.references(line):
                break
            lines.append(line)
        # A heading or lead-in line without its body is not useful guidance.
        if sum(len(line.split()) for line in lines) >= 12:
            kept.append('\n'.join(lines).rstrip())
        return kept, True
    return kept, False


def enforce_general_narrative_boundary(parsed_data, detector):
    """Apply the general-guidance boundary to a non-product response in place."""
    reply = parsed_data.get('reply') or ''
    kept, truncated = _safe_reply_prefix(reply, detector)
    removed = []
    if truncated:
        words = sum(len(p.split()) for p in kept)
        body = kept if words >= 25 else [CONTROLLED_GENERAL_GUIDANCE]
        parsed_data['reply'] = '\n\n'.join(body + [CONTROLLED_PRODUCT_NOTE])
        removed.append('reply')
    for key in list(parsed_data.keys()):
        if key in STRUCTURAL_KEYS or key in DELEGATED_KEYS or key == 'reply':
            continue
        value = parsed_data[key]
        if key == 'context_state' and isinstance(value, dict):
            for ck in list(value.keys()):
                if detector.references_any(value[ck]):
                    value.pop(ck)
                    removed.append(f'context_state.{ck}')
            continue
        if key in ('quick_replies', 'recommendations') and isinstance(value, list):
            safe = [item for item in value if not detector.references_any(item)]
            if len(safe) != len(value):
                removed.append(key)
                parsed_data[key] = safe
            continue
        if detector.references_any(value):
            # Nested structures (roadmap, diagram, visuals, comparisons) cannot be
            # separated safely: remove the whole structure.
            parsed_data[key] = None if isinstance(value, (dict, list)) else ''
            if key == 'conversation_title':
                parsed_data.pop(key)
            removed.append(key)
    parsed_data['is_verified'] = False
    parsed_data['narrative_grounding'] = {
        'mode': 'controlled' if removed else 'general_guidance',
        'product_claims': 'none',
        'removed_fields': sorted(set(removed)),
    }
    return parsed_data


def _normalize(text):
    return re.sub(r'\s+', ' ', (text or '')).strip().casefold()


class ReportProseGrounder:
    """Ground generated report prose outside the validated product section.

    Items that reference an offering are dropped unless they are verbatim
    visitor text (the visitor's own words are a record, not a CALDIM claim).
    """

    def __init__(self, detector, visitor_texts):
        self.detector = detector
        self._visitor = [_normalize(t) for t in visitor_texts if t]
        self.removed = 0

    def _visitor_authored(self, text):
        norm = _normalize(text)
        return bool(norm) and any(norm in v for v in self._visitor)

    def safe(self, text):
        if not self.detector.references(text) or self._visitor_authored(text):
            return True
        self.removed += 1
        return False

    def text(self, value, controlled=''):
        return value if (not value or self.safe(value)) else controlled

    def items(self, values):
        return [v for v in values if self.safe(v)]
