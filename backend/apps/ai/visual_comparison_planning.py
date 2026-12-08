"""Pure visual/financial proposals with explicit transitional persistence."""
import json
import logging
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional, Tuple

from django.core.exceptions import PermissionDenied
from django.db import transaction
from apps.ai.turn_contracts import ImmutableContract

logger = logging.getLogger(__name__)


@dataclass(frozen=True, repr=False)
class FinancialEvidence(ImmutableContract):
    source_category: str
    source_reference: str
    product_id: str
    facts_json: str
    assumptions_json: str


@dataclass(frozen=True, repr=False)
class VisualComparisonInput(ImmutableContract):
    conversation_id: str
    diagram_json: str
    visual_json: str
    cost_json: str
    explicit_visual_request: bool
    visitor_name: str
    company_name: str
    financial_evidence: Tuple[FinancialEvidence, ...] = ()
    validated_product_ids: Tuple[str, ...] = ()
    validated_product_fit_json: str = '{}'
    catalog_product_names: Tuple[str, ...] = ()


@dataclass(frozen=True, repr=False)
class VisualizationMutation(ImmutableContract):
    diagram_type: str
    title: str
    specification_json: str
    audit_details_json: str = ''


@dataclass(frozen=True, repr=False)
class VisualizationProposal(ImmutableContract):
    conversation_id: str
    mutations: Tuple[VisualizationMutation, ...]
    optional_invalid: bool = False
    diagram_rejected: bool = False
    product_details_removed: bool = False


@dataclass(frozen=True, repr=False)
class FinancialMutation(ImmutableContract):
    traditional_cost: str
    caldim_solution_cost: str
    annual_savings: str
    estimated_roi_months: int
    tco_breakdown_json: str
    assumptions_json: str


@dataclass(frozen=True, repr=False)
class FinancialProposal(ImmutableContract):
    conversation_id: str
    mutation: Optional[FinancialMutation]
    normalized_cost_json: str
    metrics_json: str = '{}'
    provenance_json: str = '{}'


def prepare_financial_evidence(user_message, approved_catalog, message_reference=''):
    """Read trusted input sources separately from pure planning.

    Structured customer submissions use a JSON object containing
    ``financial_evidence``. An approved product document may contain a JSON
    ``calsmart_financial_evidence`` object. Unstructured financial text is not
    treated as verified data by this adapter.
    """
    from apps.knowledge.models import KnowledgeDocument
    evidence = []
    try:
        submitted = json.loads(user_message)
    except (TypeError, ValueError):
        submitted = None
    item = submitted.get('financial_evidence') if isinstance(submitted, dict) else None
    if isinstance(item, dict) and item.get('mode') in ('customer', 'hypothetical'):
        if isinstance(item.get('facts'), dict) and isinstance(item.get('assumptions'), list):
            evidence.append(FinancialEvidence('hypothetical' if item['mode'] == 'hypothetical' else 'customer',
                'customer_message:' + str(message_reference), str(item.get('product_id') or ''),
                json.dumps(item['facts'], ensure_ascii=False), json.dumps(item['assumptions'], ensure_ascii=False)))
    product_ids = [item.id for item in approved_catalog]
    docs = KnowledgeDocument.objects.filter(product_id__in=product_ids, product__status='approved',
        product__is_active=True, is_active=True, status__in=('approved', 'published'))
    for doc in docs:
        try:
            body = json.loads(doc.raw_text)
        except (TypeError, ValueError):
            continue
        entry = body.get('calsmart_financial_evidence') if isinstance(body, dict) else None
        if (not isinstance(entry, dict) or not isinstance(entry.get('facts'), dict)
                or not isinstance(entry.get('assumptions'), list) or entry.get('conditions')):
            continue
        evidence.append(FinancialEvidence('approved_document', str(doc.id), str(doc.product_id),
            json.dumps(entry['facts'], ensure_ascii=False), json.dumps(entry['assumptions'], ensure_ascii=False)))
    return tuple(evidence)


def _match_financial_evidence(inputs, cost):
    """Resolve evidence against prepared records, never provider source labels."""
    core = ('traditional_cost', 'caldim_solution_cost', 'traditional_setup', 'alternative_setup')
    financial = cost.get('financial_inputs')
    if not isinstance(financial, dict):
        return None
    claimed_ref = cost.get('financial_source_reference')
    claimed_category = cost.get('financial_source_category')
    for source in inputs.financial_evidence:
        if source.source_category not in ('customer', 'hypothetical', 'approved_document'):
            continue
        if 'financial_source_reference' in cost and claimed_ref != source.source_reference:
            continue
        if 'financial_source_category' in cost and claimed_category != source.source_category:
            continue
        if source.source_category == 'approved_document' and (
                not source.product_id or source.product_id not in inputs.validated_product_ids
                or cost.get('product_id') != source.product_id):
            continue
        if source.source_category in ('customer', 'hypothetical') and cost.get('product_id') and not source.product_id:
            continue
        if source.product_id and cost.get('product_id') != source.product_id:
            continue
        try:
            facts, assumptions = json.loads(source.facts_json), json.loads(source.assumptions_json)
        except (TypeError, ValueError):
            continue
        if not isinstance(facts, dict) or assumptions != cost.get('assumptions'):
            continue
        values = {'traditional_cost': cost.get('traditional_cost'), 'caldim_solution_cost': cost.get('caldim_solution_cost'),
                  'traditional_setup': financial.get('traditional_setup'), 'alternative_setup': financial.get('alternative_setup')}
        if any(_decimal_value(facts.get(key), nonnegative=True) is None
               or _decimal_value(values[key], nonnegative=True) is None
               or Decimal(_decimal_value(facts[key], nonnegative=True)) != Decimal(_decimal_value(values[key], nonnegative=True))
               for key in core):
            continue
        if any(facts.get(key) != financial.get(key) for key in ('traditional_currency', 'alternative_currency',
                'traditional_period', 'alternative_period')):
            continue
        return source
    return None


def _structured_visual_claims_supported(payload, validated_product_fit_json):
    """Verify declared claims against the already validated product-fit result.

    This does not establish that arbitrary unstructured visualization prose is
    claim-free; that separate gap must not be inferred closed by this check.
    """
    fit = json.loads(validated_product_fit_json)
    approved = {}
    for item in fit.get('matched_products', []):
        if not isinstance(item, dict):
            continue
        for claim in item.get('capability_claims', []):
            if isinstance(claim, dict) and claim.get('status') in ('supported', 'conditional'):
                identity = (item.get('product_name'), claim.get('capability_id'), claim.get('description'),
                            claim.get('document_id'), claim.get('source_reference'))
                if all(isinstance(part, str) and part.strip() for part in identity):
                    approved[identity] = (claim.get('status'), claim.get('limitations') or '')
    def walk(value):
        if isinstance(value, list):
            return all(walk(item) for item in value)
        if not isinstance(value, dict):
            return True
        for key, child in value.items():
            if key in ('product_claims', 'capability_claims'):
                if not isinstance(child, list):
                    return False
                for claim in child:
                    required = {'product_name', 'capability_id', 'description', 'document_id', 'source_reference'}
                    if (not isinstance(claim, dict) or not required.issubset(claim)
                            or set(claim) - required - {'status', 'limitations'}):
                        return False
                    identity = (claim.get('product_name'), claim.get('capability_id'), claim.get('description'),
                                claim.get('document_id'), claim.get('source_reference'))
                    basis = approved.get(identity)
                    if basis is None:
                        return False
                    if basis[0] == 'conditional' and (claim.get('status') != 'conditional'
                                                       or claim.get('limitations') != basis[1]):
                        return False
                    if basis[0] == 'supported' and (claim.get('status') not in (None, 'supported')
                                                    or claim.get('limitations') not in (None, '')):
                        return False
            elif not walk(child):
                return False
        return True
    if not walk(payload):
        return False

    def has_declared_claims(value):
        if isinstance(value, list):
            return any(has_declared_claims(child) for child in value)
        if isinstance(value, dict):
            return any((key in ('product_claims', 'capability_claims') and bool(child))
                       or has_declared_claims(child) for key, child in value.items())
        return False

    if not has_declared_claims(payload):
        return True
    # A declared, validated claim does not authorize unrelated narrative
    # fields. For these visuals retain only controlled labels and exact
    # validated evidence; unstructured visuals remain a known separate gap.
    allowed = {'General process', 'General workflow', 'Product comparison', 'Capability overview',
               'workflow', 'chart', 'process', 'flowchart', 'bar', 'line', 'pie'}
    for identity, (_, limitations) in approved.items():
        allowed.update(identity)
        if limitations:
            allowed.add(limitations)

    def controlled(value, key=''):
        if key in ('product_claims', 'capability_claims'):
            return True  # already checked exactly above
        if isinstance(value, dict):
            return all(controlled(child, child_key) for child_key, child in value.items())
        if isinstance(value, list):
            return all(controlled(child, key) for child in value)
        if value is None or isinstance(value, bool):
            return True
        if isinstance(value, str):
            if key in ('id', 'source', 'target'):
                return bool(re.fullmatch(r'[A-Za-z0-9_-]{1,40}', value))
            return value in allowed
        return False

    return controlled(payload)


_CONTROLLED_NODE_KEYS = frozenset({
    'id', 'label', 'type', 'role', 'description', 'condition', 'inputs',
    'outputs', 'operation', 'group', 'layer', 'product_claims', 'capability_claims',
})
_CONTROLLED_EDGE_KEYS = frozenset({'id', 'source', 'target', 'from', 'to', 'label', 'condition', 'type'})
_CONTROLLED_VISUAL_KEYS = frozenset({
    'should_generate', 'type', 'format', 'title', 'subtitle', 'description', 'summary',
    'active_tab', 'mermaid_code', 'nodes', 'edges', 'steps', 'layers', 'modules',
    'features', 'use_cases', 'roadmap', 'tabs_data', 'comparison_data', 'metrics',
    'key_takeaways', 'data', 'labels', 'series', 'x_axis', 'y_axis', 'currency',
    'provenance', 'product_claims', 'capability_claims', 'recommended_approach',
})
_GENERIC_WORKFLOW_NOUNS = frozenset({
    'workflow', 'process', 'architecture', 'system', 'systems', 'warehouse', 'dock',
    'inventory', 'gate', 'scanner', 'scanners', 'sensor', 'sensors', 'erp', 'tally',
    'sap', 'node', 'step', 'module', 'modules', 'layer', 'layers', 'gateway',
    'engine', 'engines', 'pipeline', 'automation', 'workforce', 'maintenance',
    'energy', 'integration', 'comparison', 'chart', 'diagram', 'roadmap', 'overview',
    'central', 'legacy', 'automated', 'predictive', 'industrial', 'enterprise',
    'general', 'synthetic', 'business', 'operations', 'operational', 'supply',
    'chain', 'logistics', 'fleet', 'dispatch', 'receiving', 'putaway', 'picking',
    'quarantine', 'attendance', 'payroll', 'monitoring', 'analytics', 'reporting',
    'storage', 'database', 'cloud', 'api', 'server', 'client', 'terminal', 'terminals',
    'barcode', 'rfid', 'biometric', 'scada', 'plc', 'iot', 'iiot', 'hrms', 'cmms',
    'wms', 'tms', 'mes', 'crm', 'qc', 'po', 'grn', 'sla', 'every', 'each', 'all',
    'any', 'both', 'some', 'most', 'caldim',
})
_PRODUCT_SUFFIX_RE = re.compile(
    r'\b(?!(?:CALDIM|WMS|TMS|EMS|IMS|RIMS|TIMS|ERP|CRM|MES|AI|ML|BI|OS|UI|UX|SaaS)\b)'
    r'(?:CAL-[A-Za-z0-9-]+|CAL[A-Z]{2,}[A-Za-z0-9]*|[A-Za-z][A-Za-z0-9]*(?:WMS|TMS|EMS|IMS|RIMS|TIMS|App|Tool|Bot|Suite))\b'
)
_INDIRECT_PRODUCT_CLAIM_RE = re.compile(
    r'\b(?:unknown|fake|invented|imaginary|unverified|proprietary|our|this|the|recommended)\s+'
    r'(?:product|platform|software|tool|solution|app|application|system|module|engine|suite)\b'
    r'(?:\s+\w+){0,3}\s+'
    r'(?:automates?|performs?|supports?|provides?|delivers?|enables?|integrates?|guarantees?|'
    r'reduces?|eliminates?|achieves?|offers?|includes?|features?|handles?|manages?|tracks?|'
    r'optimizes?|syncs?|connects?|ensures?|cuts?|saves?|boosts?)',
    re.IGNORECASE,
)
_NAMED_SUBJECT_CLAIM_RE = re.compile(
    r'\b([A-Z][A-Za-z0-9_-]{2,30})\s+'
    r'(?:automates?|performs?|supports?|provides?|delivers?|enables?|integrates?|guarantees?|'
    r'reduces?|eliminates?|achieves?|offers?|includes?|features?|handles?|manages?|tracks?|'
    r'optimizes?|syncs?|connects?|ensures?)\b'
)


def _sanitize_nodes(nodes):
    if not isinstance(nodes, list):
        return []
    return [{k: v for k, v in node.items() if k in _CONTROLLED_NODE_KEYS}
            for node in nodes if isinstance(node, dict)]


def _sanitize_edges(edges):
    if not isinstance(edges, list):
        return []
    return [{k: v for k, v in edge.items() if k in _CONTROLLED_EDGE_KEYS}
            for edge in edges if isinstance(edge, dict)]


def _sanitize_visual_schema(visual):
    sanitized = {k: v for k, v in visual.items() if k in _CONTROLLED_VISUAL_KEYS}
    if 'nodes' in sanitized:
        sanitized['nodes'] = _sanitize_nodes(sanitized['nodes'])
    if 'edges' in sanitized:
        sanitized['edges'] = _sanitize_edges(sanitized['edges'])
    if isinstance(sanitized.get('tabs_data'), dict):
        clean_tabs = {}
        for tab_name, tab_val in sanitized['tabs_data'].items():
            if isinstance(tab_val, dict):
                tab_copy = dict(tab_val)
                if 'nodes' in tab_copy:
                    tab_copy['nodes'] = _sanitize_nodes(tab_copy['nodes'])
                if 'edges' in tab_copy:
                    tab_copy['edges'] = _sanitize_edges(tab_copy['edges'])
                clean_tabs[tab_name] = tab_copy
        sanitized['tabs_data'] = clean_tabs
    return sanitized


def _has_undeclared_catalog_reference(payload, catalog_product_names):
    """Conservatively catch named catalog references outside declared claims."""
    # STG-02B: shares the narrative detector, so CAL-prefixed brand tokens,
    # company offering statements and first-person offerings are caught too.
    from apps.ai.narrative_grounding import OfferingReferenceDetector
    detector = OfferingReferenceDetector(tuple(name for name in catalog_product_names
                                               if isinstance(name, str) and len(name.strip()) >= 3))
    def walk(value):
        if isinstance(value, str):
            return detector.references(value)
        if isinstance(value, list):
            return any(walk(item) for item in value)
        if isinstance(value, dict):
            return any(walk(child) for key, child in value.items()
                       if key not in ('product_claims', 'capability_claims'))
        return False
    return walk(payload)


def _has_undeclared_product_claim(payload, validated_product_fit_json, catalog_product_names):
    """Detect undeclared product claims across unstructured titles, labels, nodes, and descriptions."""
    if _has_undeclared_catalog_reference(payload, catalog_product_names):
        return True
    fit = json.loads(validated_product_fit_json or '{}')
    validated_names = {
        item.get('product_name', '').strip().casefold()
        for item in fit.get('matched_products', [])
        if isinstance(item, dict) and isinstance(item.get('product_name'), str)
    }
    skip_keys = frozenset({'product_claims', 'capability_claims', 'provenance', 'id', 'source', 'target', 'type', 'format', 'active_tab', 'currency'})

    def text_has_claim(text):
        for match in _PRODUCT_SUFFIX_RE.finditer(text):
            token = match.group(0)
            if token.casefold() not in validated_names and token.casefold() not in _GENERIC_WORKFLOW_NOUNS:
                return True
        if _INDIRECT_PRODUCT_CLAIM_RE.search(text):
            return True
        for match in _NAMED_SUBJECT_CLAIM_RE.finditer(text):
            subj = match.group(1)
            if subj.casefold() not in _GENERIC_WORKFLOW_NOUNS and subj.casefold() not in validated_names:
                return True
        return False

    def walk(value, key=''):
        if key in skip_keys:
            return False
        if isinstance(value, str):
            return text_has_claim(value)
        if isinstance(value, list):
            return any(walk(item, key) for item in value)
        if isinstance(value, dict):
            return any(walk(child, child_key) for child_key, child in value.items())
        return False

    return walk(payload)


_FINANCIAL_CHART_RE = re.compile(r'\b(cost|roi|savings|payback|tco|budget|expenditure)\b', re.IGNORECASE)


def _has_unauthorized_financial_chart(visual, inputs):
    if visual.get('type') != 'chart':
        return False
    has_numbers = any(bool(visual.get(k)) for k in ('data', 'series', 'metrics'))
    if not has_numbers:
        return False
    text = json.dumps({k: visual.get(k) for k in ('title', 'subtitle', 'labels', 'data', 'series', 'metrics') if k in visual})
    if not _FINANCIAL_CHART_RE.search(text):
        return False
    financial = plan_financial_comparison(inputs)
    if financial.mutation is not None:
        return False
    normalized = json.loads(financial.normalized_cost_json or 'null')
    return not (isinstance(normalized, dict) and normalized.get('record_status') == 'illustrative_only')


def plan_visualization_changes(inputs: VisualComparisonInput) -> VisualizationProposal:
    diagram, visual = json.loads(inputs.diagram_json), json.loads(inputs.visual_json)
    mutations, optional_invalid, diagram_rejected, product_details_removed = [], False, False, False
    if isinstance(diagram, dict) and diagram.get('should_generate'):
        json.dumps(diagram, ensure_ascii=False, allow_nan=False)
        if not _structured_visual_claims_supported(diagram, inputs.validated_product_fit_json):
            raise ValueError('Required diagram contains unsupported structured product claims')
        has_declared = any(isinstance(diagram.get(key), list) and diagram[key]
                           for key in ('product_claims', 'capability_claims'))
        if (not has_declared and _has_undeclared_product_claim(
                diagram, inputs.validated_product_fit_json, inputs.catalog_product_names)):
            diagram_rejected = True
        else:
            specification = {
                'nodes': _sanitize_nodes(diagram.get('nodes', [])),
                'edges': _sanitize_edges(diagram.get('edges', [])),
                'summary': diagram.get('summary', '') if isinstance(diagram.get('summary', ''), str) else '',
            }
            mutations.append(VisualizationMutation(diagram.get('diagram_type', 'flowchart'),
                diagram.get('title', 'Optimized Architecture'), json.dumps(specification, ensure_ascii=False, allow_nan=False)))
    if (inputs.explicit_visual_request and isinstance(visual, dict)
            and visual.get('should_generate') is not False and visual.get('title')):
        try:
            json.dumps(visual, ensure_ascii=False, allow_nan=False)
            if not _structured_visual_claims_supported(visual, inputs.validated_product_fit_json):
                raise ValueError('Optional visualization contains unsupported structured product claims')
            has_declared = any(isinstance(visual.get(key), list) and visual[key]
                               for key in ('product_claims', 'capability_claims'))
            visual = _sanitize_visual_schema(visual)
            if ('recommended_approach' in visual and not has_declared
                    and _has_undeclared_product_claim(
                        visual.get('recommended_approach'), inputs.validated_product_fit_json, inputs.catalog_product_names)):
                visual.pop('recommended_approach', None)
                product_details_removed = True
            if (not has_declared and _has_undeclared_product_claim(
                    visual, inputs.validated_product_fit_json, inputs.catalog_product_names)):
                raise ValueError('Optional visualization contains an undeclared product claim')
            if _has_unauthorized_financial_chart(visual, inputs):
                raise ValueError('Optional chart contains unauthorized financial values')
            audit = {'type': visual.get('type', 'workflow'), 'title': visual['title'],
                     'visitor_name': inputs.visitor_name, 'company_name': inputs.company_name}
            if not isinstance(audit['type'], str) or not isinstance(audit['title'], str):
                raise ValueError('Invalid optional visualization labels')
            mutations.append(VisualizationMutation(audit['type'][:30], audit['title'][:255],
                json.dumps(visual, ensure_ascii=False, allow_nan=False), json.dumps(audit, ensure_ascii=False)))
        except (TypeError, ValueError):
            optional_invalid = True
    return VisualizationProposal(inputs.conversation_id, tuple(mutations), optional_invalid,
                                 diagram_rejected, product_details_removed)


def _decimal_value(value, *, nonnegative):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        amount = Decimal(str(value))
        if (not amount.is_finite() or (nonnegative and amount < 0) or abs(amount) >= Decimal('10000000000')
                or amount != amount.quantize(Decimal('0.01'))):
            return None
        return str(amount)
    except (InvalidOperation, ValueError, OverflowError):
        return None


def calculate_financial_metrics(cost):
    """Validate explicit annual inputs and compute return using Decimal.

    Annual savings = traditional annual operating cost minus alternative annual
    operating cost. Incremental investment = alternative setup minus traditional
    setup. Payback months = investment / annual savings * 12, rounded up. First
    year ROI = (annual savings - investment) / investment * 100. The calculation
    is unavailable when either denominator is non-positive, or required source
    values, assumptions, currency or period are absent or inconsistent.
    """
    from decimal import ROUND_CEILING
    data = cost.get('financial_inputs')
    assumptions = cost.get('assumptions')
    if not isinstance(data, dict) or not isinstance(assumptions, list) or not assumptions or not all(
            isinstance(a, str) and a.strip() for a in assumptions):
        return None
    allowed_inputs = {'traditional_setup', 'alternative_setup', 'traditional_currency', 'alternative_currency',
                      'traditional_period', 'alternative_period'}
    if set(data) != allowed_inputs:
        return None
    curr1, curr2 = data.get('traditional_currency'), data.get('alternative_currency')
    if (not isinstance(curr1, str) or len(curr1) != 3 or not curr1.isalpha() or curr1 != curr1.upper()
            or curr1 != curr2 or data.get('traditional_period') != 'annual'
            or data.get('alternative_period') != 'annual' or cost.get('currency', curr1) != curr1
            or cost.get('comparison_period', 'annual') != 'annual'):
        return None
    raw = [data.get('traditional_setup'), data.get('alternative_setup'), cost.get('traditional_cost'),
           cost.get('caldim_solution_cost'), cost.get('annual_savings')]
    converted = [_decimal_value(value, nonnegative=index != 4) for index, value in enumerate(raw)]
    if any(value is None for value in converted):
        return None
    traditional_setup, alternative_setup, traditional, alternative, stated_savings = map(Decimal, converted)
    savings = traditional - alternative
    investment = alternative_setup - traditional_setup
    roi = cost.get('estimated_roi_months')
    if (savings != stated_savings or savings <= 0 or investment <= 0 or isinstance(roi, bool)
            or not isinstance(roi, int) or not 0 <= roi <= 32767):
        return None
    months = int((investment * 12 / savings).to_integral_value(rounding=ROUND_CEILING))
    if months != roi:
        return None
    roi_percent = ((savings - investment) / investment * 100).quantize(Decimal('0.01'))
    breakdown = cost.get('tco_breakdown', {})
    if not isinstance(breakdown, dict):
        return None
    expected = {'traditional_setup': traditional_setup, 'alternative_setup': alternative_setup,
                'traditional_annual_operating': traditional, 'alternative_annual_operating': alternative}
    for key, value in breakdown.items():
        if key in expected:
            number = _decimal_value(value, nonnegative=True)
            if number is None or Decimal(number) != expected[key]:
                return None
        elif not isinstance(value, str) or value not in assumptions:
            # Unmapped breakdowns must be explicitly included in the sourced assumptions.
            return None
    for key, expected_value in (('roi_percent', roi_percent), ('first_year_roi_percent', roi_percent),
                                ('incremental_setup_cost', investment), ('payback_months', Decimal(months))):
        if key in cost:
            number = _decimal_value(cost[key], nonnegative=key in ('incremental_setup_cost', 'payback_months'))
            if number is None or Decimal(number) != expected_value:
                return None
    return {'annual_savings': str(savings), 'incremental_setup_cost': str(investment),
            'payback_months': months, 'first_year_roi_percent': str(roi_percent), 'currency': curr1}


def _without_nonfinite(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, list):
        return [_without_nonfinite(item) for item in value]
    if isinstance(value, dict):
        return {key: _without_nonfinite(item) for key, item in value.items()}
    return value


def plan_financial_comparison(inputs: VisualComparisonInput) -> FinancialProposal:
    """Validate supplied amounts without synthesizing missing financial data."""
    cost = json.loads(inputs.cost_json)
    if cost is not None and not isinstance(cost, dict):
        return FinancialProposal(inputs.conversation_id, None,
            json.dumps({'should_include': False, 'record_status': 'unavailable_incomplete_values'}))
    if cost is None:
        return FinancialProposal(inputs.conversation_id, None,
                                 json.dumps(_without_nonfinite(cost), ensure_ascii=False, allow_nan=False))
    if cost.get('should_include') is None or cost.get('should_include') is False:
        material = ('traditional_cost', 'caldim_solution_cost', 'annual_savings', 'estimated_roi_months',
                    'roi_percent', 'first_year_roi_percent', 'payback_months', 'incremental_setup_cost')
        if any(key in cost for key in material):
            cost = {'should_include': False, 'record_status': 'unavailable_incomplete_values',
                    'provenance': {'verification_status': 'unsupported',
                                   'limitations': 'Financial values were not submitted for validated comparison.'}}
        else:
            # An unused provider object cannot attest its own provenance.
            cost = {key: cost[key] for key in ('should_include', 'record_status') if key in cost}
            if cost.get('record_status') != 'unavailable_incomplete_values':
                cost.pop('record_status', None)
        return FinancialProposal(inputs.conversation_id, None,
                                 json.dumps(_without_nonfinite(cost), ensure_ascii=False, allow_nan=False))
    allowed = {'should_include', 'traditional_cost', 'caldim_solution_cost', 'annual_savings',
               'estimated_roi_months', 'assumptions', 'tco_breakdown', 'financial_inputs', 'currency',
               'comparison_period', 'roi_percent', 'first_year_roi_percent', 'incremental_setup_cost',
               'payback_months', 'product_id', 'financial_source_reference', 'financial_source_category'}
    cost = {key: value for key, value in cost.items() if key in allowed}
    invalid_include = cost.get('should_include') is not True
    values = [_decimal_value(cost.get(key), nonnegative=key != 'annual_savings') for key in
              ('traditional_cost', 'caldim_solution_cost', 'annual_savings')]
    roi = cost.get('estimated_roi_months')
    breakdown, assumptions = cost.get('tco_breakdown', {}), cost.get('assumptions', [])
    try:
        if not isinstance(breakdown, dict) or not isinstance(assumptions, list):
            raise ValueError('Invalid financial context')
        breakdown_json = json.dumps(breakdown, ensure_ascii=False, allow_nan=False)
        assumptions_json = json.dumps(assumptions, ensure_ascii=False, allow_nan=False)
        valid_context = all(isinstance(item, str) for item in assumptions)
    except (TypeError, ValueError):
        valid_context = False
    metrics = calculate_financial_metrics(cost)
    source = _match_financial_evidence(inputs, cost)
    if (invalid_include or any(value is None for value in values) or isinstance(roi, bool) or not isinstance(roi, int)
            or not 0 <= roi <= 32767 or not valid_context or metrics is None or source is None):
        # Preserve source-cost fields but do not display unvalidated derived
        # values; suppress charts and persistence until inputs are complete.
        cost['should_include'] = False
        cost['record_status'] = 'unavailable_incomplete_values'
        for key in ('traditional_cost', 'caldim_solution_cost'):
            if key in cost and (source is None or _decimal_value(cost[key], nonnegative=True) is None):
                cost[key] = None
        if source is None:
            financial = cost.get('financial_inputs')
            if isinstance(financial, dict):
                cost['financial_inputs'] = {key: None for key in financial}
            if 'assumptions' in cost:
                cost['assumptions'] = None
            if 'tco_breakdown' in cost:
                cost['tco_breakdown'] = None
            cost.pop('financial_source_reference', None)
            cost.pop('financial_source_category', None)
            cost['provenance'] = {'verification_status': 'unsupported',
                                  'limitations': 'No matching prepared financial evidence was found.'}
        else:
            cost['provenance'] = {'source_category': source.source_category, 'source_reference': source.source_reference,
                'verification_status': ('customer_reported' if source.source_category == 'customer' else
                                        'illustrative' if source.source_category == 'hypothetical' else 'approved_document'),
                'limitations': ('Source data requires additional compatible inputs before calculation; '
                                'customer statements are not independently verified.')}
        for key in ('annual_savings', 'estimated_roi_months', 'roi_percent', 'first_year_roi_percent',
                    'payback_months', 'incremental_setup_cost'):
            if key in cost:
                cost[key] = None
        return FinancialProposal(inputs.conversation_id, None, json.dumps(_without_nonfinite(cost), ensure_ascii=False, allow_nan=False))
    provenance = {'source_category': source.source_category, 'source_reference': source.source_reference,
                  'product_id': source.product_id or None,
                  'verification_status': ('customer_reported' if source.source_category == 'customer' else
                                          'illustrative' if source.source_category == 'hypothetical' else 'approved_document'),
                  'limitations': ('Customer-provided information has not been independently verified.'
                                  if source.source_category == 'customer' else
                                  'Illustrative scenario; not actual pricing or guaranteed savings.'
                                  if source.source_category == 'hypothetical' else
                                  'Approved document applies only to the stated product and conditions.')}
    basis = cost['financial_inputs']
    provenance['inputs'] = {
        key: {'value': value, 'currency': basis['traditional_currency'], 'period': period,
              'source_category': source.source_category, 'source_reference': source.source_reference,
              'verification_status': provenance['verification_status'], 'assumptions': list(assumptions),
              'limitations': provenance['limitations']}
        for key, value, period in (
            ('traditional_cost', cost['traditional_cost'], 'annual'),
            ('caldim_solution_cost', cost['caldim_solution_cost'], 'annual'),
            ('traditional_setup', basis['traditional_setup'], 'one_time'),
            ('alternative_setup', basis['alternative_setup'], 'one_time'))}
    cost['provenance'] = provenance
    metrics['provenance'] = provenance
    if source.source_category == 'hypothetical':
        cost['record_status'] = 'illustrative_only'
        return FinancialProposal(inputs.conversation_id, None, json.dumps(cost, ensure_ascii=False),
                                 json.dumps(metrics, ensure_ascii=False), json.dumps(provenance, ensure_ascii=False))
    persisted_assumptions = list(assumptions) + [
        f"Financial basis: {provenance['verification_status']} ({source.source_reference}). {provenance['limitations']}"]
    mutation = FinancialMutation(*values, roi, breakdown_json, json.dumps(persisted_assumptions, ensure_ascii=False))
    return FinancialProposal(inputs.conversation_id, mutation, json.dumps(cost, ensure_ascii=False),
                             json.dumps(metrics, ensure_ascii=False), json.dumps(provenance, ensure_ascii=False))


def apply_visualization_proposal(proposal: VisualizationProposal, conversation):
    from apps.diagrams.models import GeneratedDiagram
    from apps.core.models import ActivityAuditLog
    if str(conversation.id) != proposal.conversation_id:
        raise PermissionDenied('Visualization proposal belongs to another conversation')
    with transaction.atomic():
        records, optional_failed = [], proposal.optional_invalid
        for item in proposal.mutations:
            try:
                # The legacy visual-representation path is optional; its
                # savepoint keeps a caught failure from poisoning the outer turn.
                with transaction.atomic():
                    record = GeneratedDiagram.objects.create(conversation=conversation, diagram_type=item.diagram_type,
                        title=item.title, specification=json.loads(item.specification_json))
                    if item.audit_details_json:
                        ActivityAuditLog.objects.create(actor_type='ai', actor_id='gemini',
                            action='visual_representation_generated', resource_type='GeneratedDiagram',
                            resource_id=str(conversation.id), details=json.loads(item.audit_details_json))
                records.append(record)
            except Exception:
                if not item.audit_details_json:
                    raise
                optional_failed = True
                logger.exception('Optional visual representation could not be persisted')
        return records, optional_failed


def apply_financial_proposal(proposal: FinancialProposal, conversation):
    from apps.recommendations.models import SolutionComparison
    if str(conversation.id) != proposal.conversation_id:
        raise PermissionDenied('Financial proposal belongs to another conversation')
    if proposal.mutation is None:
        return None
    item = proposal.mutation
    with transaction.atomic():
        return SolutionComparison.objects.create(conversation=conversation, traditional_cost=Decimal(item.traditional_cost),
            caldim_solution_cost=Decimal(item.caldim_solution_cost), annual_savings=Decimal(item.annual_savings),
            estimated_roi_months=item.estimated_roi_months, tco_breakdown=json.loads(item.tco_breakdown_json),
            assumptions=json.loads(item.assumptions_json))
