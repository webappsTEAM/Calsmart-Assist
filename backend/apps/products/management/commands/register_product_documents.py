"""Register additional product source documents for administrator review.

Documents are created as ``pending_approval`` and linked by product id from an
explicit manifest; nothing is approved or published. Each document's own header
must declare the product it describes, and files containing credential values
are refused. Existing documents are never modified or overwritten.
"""
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

# (source file relative to the repository, product slug, product identity the document
# declares in its own header, title for the knowledge base)
MANIFEST = (
    ('rag project/CALBUY_TECH_STACK_AND_MODULES.md', 'calbuy', 'CALBUY Procurement AI',
     'CALBUY Procurement AI — Tech Stack & Module Architecture'),
    ('rag project/CALEMS_TECH_STACK_AND_MODULES.md', 'calems', 'CALems',
     'CALems — Architecture, Tech Stack & Module Reference'),
    ('EMS.txt', 'calems', 'CALems: Complete Module Blueprint',
     'CALems — Complete Module Blueprint & Deep-Dive Encyclopedia'),
    ('rag project/CalTIMS_Tech_Stack_and_Modules.md', 'caltims', 'CalTIMS',
     'CALTIMS — Tech Stack & Module Architecture Guide'),
    ('rag project/CALRIMS_TECH_STACK_AND_MODULES_REFERENCE.md', 'calrims', 'CALRIMS',
     'CALRIMS — Tech Stack & Modules Reference Guide'),
    ('rag project/calcart-tech-stack-and-modules-reference-guide.md', 'calcart', 'CALCart',
     'Cal Cart — Tech Stack & Modules Reference Guide'),
    ('callogisitic.txt', 'cal-logistics', 'CAL Logistics is an integrated logistics platform',
     'CAL Logistics — Project Overview & Key Modules'),
)

# Not registered: CAL_LOGISTICS_PROJECT_OVERVIEW.md contains a login-credentials
# table; CalSteel, Steel Estimation, CALProjects and Voomet are not catalog products.
CREDENTIAL_PATTERNS = (
    re.compile(r'password\s*[:=]\s*\S', re.I),
    re.compile(r'\|\s*password\s*\|', re.I),
    re.compile(r'AIza[0-9A-Za-z_-]{20,}'),
    re.compile(r'\bgsk_[0-9A-Za-z]{10,}'),
    re.compile(r'\bsk-[0-9A-Za-z]{16,}'),
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    re.compile(r'\b(?:postgres(?:ql)?|mongodb(?:\+srv)?|mysql|redis)://[^\s:/]+:[^\s@]+@', re.I),
)


def credential_findings(text):
    return [p.pattern for p in CREDENTIAL_PATTERNS if p.search(text)]


class Command(BaseCommand):
    help = 'Register product source documents as pending administrator review (never approves or overwrites).'

    def add_arguments(self, parser):
        parser.add_argument('--source-dir', default=str(Path(settings.BASE_DIR).parent),
                            help='Directory containing the repository source documents.')
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        from apps.core.management.commands.ingest_project_knowledge import semantic_chunk_text as semantic_chunks
        from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument, KnowledgeRevision
        from apps.products.models import Product
        from apps.products.evidence import document_checksum
        base = Path(options['source_dir'])
        created = skipped = 0
        for rel, slug, declared, title in MANIFEST:
            path = base / rel
            if not path.is_file():
                self.stdout.write(f'SKIP missing file: {rel}')
                skipped += 1
                continue
            text = path.read_text(encoding='utf-8', errors='replace').strip()
            product = Product.objects.filter(slug=slug).first()
            if product is None:
                raise CommandError(f'Product {slug!r} does not exist; refusing to guess an association.')
            if declared.casefold() not in text[:1500].casefold():
                raise CommandError(f'{rel} does not declare {declared!r} in its header; association not proven.')
            if credential_findings(text):
                raise CommandError(f'{rel} contains credential-like values; it must not enter the knowledge base.')
            if KnowledgeDocument.objects.filter(title=title).exists():
                self.stdout.write(f'KEEP existing document: {title}')
                skipped += 1
                continue
            same = next((d for d in KnowledgeDocument.objects.filter(is_active=True).only('title', 'raw_text')
                         if (d.raw_text or '').strip() == text), None)
            if same is not None:
                self.stdout.write(f'ALREADY PRESENT {rel} as "{same.title}"; not duplicated')
                skipped += 1
                continue
            if options['dry_run']:
                self.stdout.write(f'WOULD REGISTER {title} -> {product.name}')
                continue
            with transaction.atomic():
                doc = KnowledgeDocument.objects.create(
                    product=product, title=title, source_type='txt', status='pending_approval',
                    raw_text=text, uploaded_by='register_product_documents', submitted_by='register_product_documents',
                    review_notes=f'Source file: {rel}. Registered for administrator review; not yet used for answers.')
                for idx, part in enumerate(semantic_chunks(text)):
                    KnowledgeChunk.objects.create(document=doc, chunk_index=idx, chunk_text=part,
                                                  metadata={'source_file': rel, 'product_slug': slug})
                KnowledgeRevision.objects.create(document=doc, version=doc.version, action='registered_for_review',
                                                  actor='register_product_documents', from_status='',
                                                  to_status='pending_approval', content_checksum=document_checksum(text))
            created += 1
            self.stdout.write(f'REGISTERED {title} -> {product.name} (pending administrator approval)')
        self.stdout.write(f'Done: {created} registered, {skipped} skipped. Nothing was approved or published.')
