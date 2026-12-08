"""Prepare DATA-01 evidence proposals for administrator review.

Reads ``evidence_data/capability_evidence_spec.json``, locates each passage by its
anchors in the product's own document and records it as a *proposed*
``CapabilityEvidence`` row. It never approves, never edits capability records,
never touches reviewed (approved/rejected) evidence and fails closed when an
anchor, document or capability cannot be resolved exactly.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

SPEC = Path(__file__).resolve().parents[2] / 'evidence_data' / 'capability_evidence_spec.json'


def load_spec(path=SPEC):
    return json.loads(Path(path).read_text(encoding='utf-8'))


class Command(BaseCommand):
    help = 'Record DATA-01 evidence proposals (status "proposed"); administrators approve or reject them.'

    def add_arguments(self, parser):
        parser.add_argument('--spec', default=str(SPEC))
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        from apps.knowledge.models import KnowledgeDocument
        from apps.products.evidence import document_checksum, extract_passage, section_of, validate_proposal
        from apps.products.models import CapabilityEvidence, Product
        spec = load_spec(options['spec'])
        created = kept = unavailable = 0
        problems = []
        with transaction.atomic():
            for item in spec['proposals']:
                label = f"{item['product']} / {item['capability']}"
                product = Product.objects.filter(slug=item['product']).first()
                if product is None:
                    self.stdout.write(f'UNAVAILABLE {label}: product is not in the catalog')
                    unavailable += 1
                    continue
                caps = list(product.capabilities.filter(name=item['capability'], is_active=True))
                if len(caps) != 1:
                    problems.append(f'{label}: {len(caps)} matching capability records')
                    continue
                titles = spec['documents'][item['document']]
                titles = [titles] if isinstance(titles, str) else titles
                doc = next((d for t in titles for d in KnowledgeDocument.objects.filter(title=t, is_active=True)[:1]), None)
                title = ' / '.join(titles)
                if doc is None:
                    self.stdout.write(f'UNAVAILABLE {label}: document "{title}" is not registered')
                    unavailable += 1
                    continue
                try:
                    passage = extract_passage(doc.raw_text, item['start'], item.get('end'), item.get('end_line_containing'))
                    validate_proposal(caps[0], doc, passage)
                except ValueError as exc:
                    problems.append(f'{label}: {exc}')
                    continue
                existing = CapabilityEvidence.objects.filter(capability=caps[0], document=doc, excerpt=passage).first()
                if existing is not None:
                    kept += 1
                    continue
                if not options['dry_run']:
                    CapabilityEvidence.objects.create(
                        capability=caps[0], document=doc, section=section_of(doc.raw_text, passage), excerpt=passage,
                        limitations=item.get('limitations', ''), document_checksum=document_checksum(doc.raw_text),
                        status='proposed', prepared_by='prepare_capability_evidence',
                        review_notes=f"Preparer assessment: {item['assessment']}. Awaiting administrator review.")
                created += 1
            if problems:
                raise CommandError('Evidence preparation stopped; nothing was saved:\n  ' + '\n  '.join(problems))
            if options['dry_run']:
                transaction.set_rollback(True)
        for item in spec.get('missing', []):
            self.stdout.write(f"MISSING EVIDENCE {item['product']} / {item['capability']}: {item['required']}")
        verb = 'would be proposed' if options['dry_run'] else 'proposed'
        self.stdout.write(f'Done: {created} {verb}, {kept} already present, {unavailable} awaiting a product or document, '
                          f"{len(spec.get('missing', []))} without evidence. Nothing was approved.")
