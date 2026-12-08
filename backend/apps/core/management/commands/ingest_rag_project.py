import hashlib
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.core.management.commands.ingest_project_knowledge import semantic_chunk_text
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument, KnowledgeRevision
from apps.products.models import Product, ProductCapability


RAG_DOCUMENTS = [
    {
        'filename': 'CAL_Asset_Management_Tech_Stack_and_Modules_Reference.md',
        'doc_title': 'CAL Asset Management — Tech Stack & Modules Reference',
        'product': {
            'slug': 'asset-management',
            'name': 'CAL Asset Management',
            'category': 'Asset Management & Plant Operations',
            'tagline': 'Enterprise Equipment Lifecycle, 7-Stage DAG Approval Matrix & Asset Tracking Portal',
            'description': (
                'Enterprise-grade asset management and equipment operations platform covering '
                'physical asset tagging, 7-stage DAG approval matrix, visual workflow studio, '
                '10-point SOP audit, CAD quarantine, predictive lead-time estimation, and vendor QCD scoring.'
            ),
            'maturity': 'ga',
            'display_order': 5,
        },
    },
    {
        'filename': 'CAL_LOGISTICS_PROJECT_OVERVIEW.md',
        'doc_title': 'CAL Logistics (WMS + TMS) — Project Overview & Technical Reference',
        'product': {
            'slug': 'cal-logistics',
            'name': 'CAL Logistics (WMS + TMS)',
            'category': 'Supply Chain & Logistics',
            'tagline': 'Integrated 3D Warehouse Management & Transport Management Command Center',
            'description': (
                'Integrated Warehouse Management System (WMS) and Transport Management System (TMS) '
                'with 3D warehouse digital twin, slotting, dispatch, fleet tracking, and supply chain execution.'
            ),
            'maturity': 'ga',
            'display_order': 1,
        },
    },
    {
        'filename': 'CALBUY_TECH_STACK_AND_MODULES.md',
        'doc_title': 'CALBUY — Tech Stack & Modules Reference',
        'product': {
            'slug': 'calbuy',
            'name': 'CALBUY',
            'category': 'Procurement & Spend Management',
            'tagline': 'Enterprise Procurement, Vendor Portal & Purchase Order Automation',
            'description': (
                'Enterprise procurement and sourcing platform automating requisitions, RFQ/RFP vendor bidding, '
                'purchase order approvals, GRN matching, and supplier performance management.'
            ),
            'maturity': 'ga',
            'display_order': 4,
        },
    },
    {
        'filename': 'calcart-tech-stack-and-modules-reference-guide.md',
        'doc_title': 'Cal Cart — Tech Stack & Modules Reference Guide',
        'product': {
            'slug': 'calcart',
            'name': 'Cal Cart',
            'category': 'E-Commerce & Modular Commerce',
            'tagline': 'Enterprise Modular Commerce Engine & Multi-Channel Storefront',
            'description': (
                'Enterprise modular B2B/B2C commerce engine featuring catalog management, pricing rules, '
                'cart/checkout orchestration, order fulfillment, and analytics.'
            ),
            'maturity': 'ga',
            'display_order': 7,
        },
    },
    {
        'filename': 'CALEMS_TECH_STACK_AND_MODULES.md',
        'doc_title': 'CALems — Tech Stack & Modules Reference',
        'product': {
            'slug': 'calems',
            'name': 'CALems (Enterprise Management Suite)',
            'category': 'Enterprise Resource & Workforce Management',
            'tagline': 'Enterprise Master Blueprint & Employee Lifecycle Suite',
            'description': (
                'Comprehensive Enterprise Management Suite unifying HR, employee lifecycle, '
                'operations, finance, compliance, and executive analytics.'
            ),
            'maturity': 'ga',
            'display_order': 2,
        },
    },
    {
        'filename': 'CALProjects_project_description.md.md',
        'doc_title': 'CALProjects — Technical Architecture & Modules Reference',
        'product': {
            'slug': 'calprojects',
            'name': 'CALProjects',
            'category': 'Project Portfolio & Industrial Analytics',
            'tagline': 'Industrial Analytics, 5-Gate Governance & Project Command Center',
            'description': (
                'Industrial Analytics & Project Command Center built with React 18, Vite, Redux Toolkit, '
                'TanStack React Query, ECharts/Recharts, and Handsontable for WBS milestone tracking, '
                '5-gate automotive stage-gate governance, budget control, audio-to-action MoM, '
                'PPAP quality validation, predictive risk insights, and one-click PDF/PPTX/XLSX exports.'
            ),
            'maturity': 'ga',
            'display_order': 9,
            'industries': [
                'Automotive & Tier-1 Suppliers',
                'Discrete Manufacturing',
                'Industrial R&D & Engineering',
                'Enterprise PMO & Operations',
            ],
            'supported_problems': [
                'Fragmented spreadsheet project trackers and manual status reporting',
                'Lack of standardized 5-gate stage-gate governance and PPAP tracking',
                'Delayed visibility into budget variances and critical-path schedule slips',
                'Unstructured meeting minutes without owner-tracked action items',
            ],
            'capabilities': [
                ('Executive Portfolio Dashboards & KPI Analytics',
                 'Real-time portfolio health, milestone completion, budget burn, and risk visualizations via Apache ECharts and Recharts with PDF/PPTX export.', True),
                ('Automotive 5-Gate Stage-Gate Governance & PPAP',
                 'Structured five-gate review governance (kickoff, design, gen1, pilot, launch) with deliverable checklists, G/Y/R tracking, and PPAP validation.', True),
                ('Two-Way Handsontable & Part/BOM Tracker Sync',
                 'In-browser Excel-like Handsontable grids with automated .xlsx/.csv ingestion, field validation, and Part Master/BOM synchronization.', True),
                ('WBS Milestones, Critical Path & Budget Control',
                 'Central project registry tracking WBS dependencies, baseline vs. actuals, multi-currency budgets, and variance alerts.', True),
                ('Audio-to-Action Meetings & Minutes of Meeting (MoM)',
                 'Meeting audio recording, transcription, and LLM-powered extraction of structured decisions and owner-assigned action items.', True),
                ('Predictive Risk, Anomaly Detection & AI Assistant',
                 'Predictive delay/defect scoring, cost anomaly detection, failure pattern analysis, and MCP-enabled AI assistant.', True),
            ],
        },
    },
    {
        'filename': 'CALRIMS_TECH_STACK_AND_MODULES_REFERENCE.md',
        'doc_title': 'CALRIMS — Tech Stack & Modules Reference',
        'product': {
            'slug': 'calrims',
            'name': 'CALRIMS',
            'category': 'HR Tech & Recruitment',
            'tagline': 'AI-Powered Talent Acquisition & Recruitment Operating System',
            'description': (
                'AI-powered recruitment information management system automating requisition intake, '
                'candidate parsing, interview scheduling, scoring, and offer workflows.'
            ),
            'maturity': 'ga',
            'display_order': 8,
        },
    },
    {
        'filename': 'CalSteel_Project_Overview.md',
        'doc_title': 'CalSteel — AI Structural Steel Takeoff, Estimation & 3D Reconstruction Overview',
        'product': {
            'slug': 'calsteel',
            'name': 'CalSteel',
            'category': 'Structural Engineering & Construction AI',
            'tagline': 'From 2D Structural Blueprints to Complete 3D Models & BOM in Minutes',
            'description': (
                'AI-powered structural steel takeoff, estimation, and 3D reconstruction platform. '
                'Combines Computer Vision (Ultralytics YOLO, EasyOCR/Tesseract) and Gemini grid reconciliation '
                'to convert multi-page 2D structural PDF blueprints into verified columns, beams, braces, '
                'engineering-validated BOMs, and connected 3D IFC structural models.'
            ),
            'maturity': 'ga',
            'display_order': 10,
            'industries': [
                'Structural Steel Fabrication',
                'AEC & Construction Engineering',
                'Industrial & Commercial Infrastructure',
            ],
            'supported_problems': [
                'Slow manual 2D blueprint takeoff and member schedule cross-referencing',
                'Error-prone manual steel weight, bolt, and weld estimation in spreadsheets',
                'Time-consuming manual 3D BIM rebuilding from 2D PDF framing plans',
            ],
            'capabilities': [
                ('AI Blueprint Ingestion & Multi-Modal CV Extraction',
                 'Ingests multi-page structural PDFs (up to 500 MB) using Ultralytics YOLO, OCR, and Gemini grid reconciliation to detect columns, beams, braces, and connections.', True),
                ('3D Structural Reconstruction & IFC / BOM Export',
                 'Snaps 2D floor plans into a unified Three.js 3D node-and-member structural model with one-click IFC, Excel BOM, and PDF report exports.', True),
                ('Interactive Takeoff & Blueprint Review Workspace',
                 'Overlays detected members on blueprints with zoom/pan/ruler/crop tools, scale & T.O.S. controls, and instant member editing.', True),
                ('Engineering Build Engine & AISC/AWS Validation',
                 'Computes reactions, checks AWS/AISC standards, builds column/brace schedules, and generates complete material Bills of Materials.', True),
            ],
        },
    },
    {
        'filename': 'PROJECT_DOCUMENTATION.md',
        'doc_title': 'CALMISC — Technical Overview & Modules',
        'product': {
            'slug': 'calmisc',
            'name': 'CALMISC',
            'category': 'Miscellaneous Steel & Stair Estimation',
            'tagline': 'Interactive 3D Stair, Landing & Railing Configurator and Steel Estimation System',
            'description': (
                'Full-stack miscellaneous steel estimation system featuring an interactive Three.js / React Three Fiber '
                '3D configurator for multi-flight stairs, landings, guardrails, and wall grab rails. Computes live '
                'AISC weights, shop/field labor hours, and company-scoped pricing overrides with one-click PDF and Excel estimate exports.'
            ),
            'maturity': 'ga',
            'display_order': 12,
            'industries': [
                'Miscellaneous Metals & Stair Fabrication',
                'Commercial & Industrial Steel Detailing',
                'Architectural Metalwork Contractors',
            ],
            'supported_problems': [
                'Complex manual weight and labor estimation for custom stairs, landings, and railings',
                'Inconsistent steel, galvanize, powder-coat, and anchor pricing across estimators',
                'Lack of instant 3D visual verification during steel estimation',
            ],
            'capabilities': [
                ('Interactive 3D Stair, Landing & Railing Configurator',
                 'Real-time Three.js / React Three Fiber 3D modeling for multi-flight stairs, landings, guardrails, and wall grab rails.', True),
                ('AISC Weight & Shop/Field Labor Estimation Engine',
                 'Live backend calculation of structural weights, imperial feet-inches conversions, shop/field hours, and total project costs.', True),
                ('Global & Company-Scoped Pricing Matrix',
                 'Configurable rates for steel per lb, shop/field hourly rates, galvanizing, powder coating, embedded/anchored mounting, and Excel rate import.', True),
                ('Customer Master, Calculators & PDF/Excel Exports',
                 'Includes imperial architectural calculators, sticky notes, attachments, and formatted jsPDF/ExcelJS estimate reports.', True),
            ],
        },
    },
    {
        'filename': 'CalTIMS_Tech_Stack_and_Modules.md',
        'doc_title': 'CALTIMS — Tech Stack & Modules Reference',
        'product': {
            'slug': 'caltims',
            'name': 'CALTIMS',
            'category': 'Workforce & Payroll Management',
            'tagline': 'Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS',
            'description': (
                'Enterprise workforce, geofence attendance, shift scheduling, and 7th CPC government '
                'payroll operating system.'
            ),
            'maturity': 'ga',
            'display_order': 3,
        },
    },
    {
        'filename': 'VOOMET_TECH_STACK_AND_MODULES_GUIDE.md',
        'doc_title': 'Interior Management SaaS — Tech Stack & Modules Guide',
        'product': {
            'slug': 'interior-management',
            'name': 'Interior Management',
            'category': 'Interior Design & Turnkey Execution SaaS',
            'tagline': 'Multi-Tenant AI-Native Interior Management & Execution SaaS',
            'description': (
                'Multi-tenant, AI-native Interior Management & Execution SaaS unifying lead capture, '
                '2D/3D spatial design (Three.js/React Three Fiber), Customer & In-House BOQ estimation, '
                'commercial proposals, procurement, factory cut-list production, site DPR execution, '
                'quality snagging, financial accounting, and handover aftercare on PostgreSQL/Prisma.'
            ),
            'maturity': 'ga',
            'display_order': 11,
            'industries': [
                'Interior Design Studios',
                'Turnkey Fit-Out Contractors',
                'Modular Furniture & Millwork Manufacturing',
                'Commercial & Residential Real Estate Execution',
            ],
            'supported_problems': [
                'Disconnected 2D/3D design, BOQ estimation, and factory cut-list workflows',
                'Margin leakage between client proposals, site variations, and procurement actuals',
                'Lack of real-time site Daily Progress Reports (DPR), snag closure, and warranty tracking',
                'Manual multi-project vendor payables and inventory dispatch reconciliation',
            ],
            'capabilities': [
                ('2D/3D Design Studio & Auto-Furnish Engine',
                 'Three.js / React Three Fiber spatial design suite supporting PDF/SVG/raster floor-plan extraction, parametric walls, Auto-Furnish, and FF&E schedules.', True),
                ('Customer & In-House BOQ, Costing & Change Orders',
                 'Dual client/internal BOQ management with revision tracking, project budget baselines, cost ledger actuals, and post-contract variation routing.', True),
                ('Procurement, Inventory & Modular Cut-List Production',
                 'End-to-end PR/RFQ/PO/GRN workflows, multi-warehouse stock ledger, and factory panel cut-list import with WIP stage tracking.', True),
                ('Site Operations, Quality Snagging & Handover Aftercare',
                 'Digital Daily Progress Reports (DPR), labour attendance, photo-backed snag/defect SLAs, handover dossiers, and warranty ticketing.', True),
                ('Multi-Tenant SaaS Security & Safe AI Gateway',
                 'PostgreSQL/Prisma multi-tenancy with plan entitlements, RBAC, Razorpay billing, and a metered multi-provider AI agent gateway with 15 operational tools.', True),
            ],
        },
    },
]


class Command(BaseCommand):
    help = 'Ingests all 11 CALDIM product markdown documents from "rag project/" into the RAG knowledge base.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source-dir',
            default='',
            help='Optional path to the rag project directory (defaults to <repo_root>/rag project).',
        )

    def handle(self, *args, **options):
        custom_dir = (options.get('source_dir') or '').strip()
        if custom_dir:
            rag_dir = Path(custom_dir)
        else:
            rag_dir = settings.BASE_DIR.parent / 'rag project'
            if not rag_dir.exists():
                rag_dir = settings.BASE_DIR / 'rag project'

        if not rag_dir.exists():
            self.stdout.write(self.style.ERROR(f"RAG source directory not found: {rag_dir}"))
            return

        now = timezone.now()
        total_docs = 0
        total_chunks = 0

        for spec in RAG_DOCUMENTS:
            file_path = rag_dir / spec['filename']
            if not file_path.exists():
                self.stdout.write(self.style.WARNING(f"Skipping missing file: {file_path}"))
                continue

            raw_text = file_path.read_text(encoding='utf-8', errors='replace').strip()
            if not raw_text:
                self.stdout.write(self.style.WARNING(f"Skipping empty file: {file_path}"))
                continue

            checksum = hashlib.sha256(raw_text.encode('utf-8')).hexdigest()
            chunks = semantic_chunk_text(raw_text, chunk_size=900, overlap=140, max_chunk=1300)

            with transaction.atomic():
                p_spec = spec['product']
                product, p_created = Product.objects.get_or_create(
                    slug=p_spec['slug'],
                    defaults={
                        'name': p_spec['name'],
                        'category': p_spec['category'],
                        'tagline': p_spec['tagline'],
                        'description': p_spec['description'],
                        'maturity': p_spec['maturity'],
                        'display_order': p_spec['display_order'],
                        'industries': p_spec.get('industries', []),
                        'supported_problems': p_spec.get('supported_problems', []),
                        'status': 'approved',
                        'is_active': True,
                    },
                )
                if p_created:
                    self.stdout.write(self.style.SUCCESS(f"Created Product: {product.name} ({product.slug})"))
                elif 'capabilities' in p_spec or 'industries' in p_spec:
                    product.name = p_spec['name']
                    product.category = p_spec['category']
                    product.tagline = p_spec['tagline']
                    product.description = p_spec['description']
                    product.maturity = p_spec['maturity']
                    product.display_order = p_spec['display_order']
                    if p_spec.get('industries'):
                        product.industries = p_spec['industries']
                    if p_spec.get('supported_problems'):
                        product.supported_problems = p_spec['supported_problems']
                    product.status = 'approved'
                    product.is_active = True
                    product.save()

                for cap_name, cap_desc, is_ver in p_spec.get('capabilities', []):
                    ProductCapability.objects.update_or_create(
                        product=product,
                        name=cap_name,
                        defaults={'description': cap_desc, 'is_verified': is_ver},
                    )

                doc, d_created = KnowledgeDocument.objects.get_or_create(
                    title=spec['doc_title'],
                    defaults={
                        'product': product,
                        'source_type': 'txt',
                        'status': 'published',
                        'raw_text': raw_text,
                        'uploaded_by': 'RAG Ingestion Pipeline',
                        'approved_by': 'CALDIM System Admin',
                        'submitted_by': 'RAG Ingestion Pipeline',
                        'reviewed_by': 'CALDIM System Admin',
                        'published_at': now,
                        'is_active': True,
                    },
                )

                if not d_created:
                    doc.product = product
                    doc.source_type = 'txt'
                    doc.status = 'published'
                    doc.raw_text = raw_text
                    doc.version = (doc.version or 1) + 1
                    doc.approved_by = doc.approved_by or 'CALDIM System Admin'
                    doc.reviewed_by = doc.reviewed_by or 'CALDIM System Admin'
                    doc.published_at = now
                    doc.is_active = True
                    doc.save()
                    doc.chunks.all().delete()

                chunk_objs = [
                    KnowledgeChunk(
                        document=doc,
                        chunk_index=idx,
                        chunk_text=chunk_text,
                        metadata={
                            'source_file': spec['filename'],
                            'product_slug': product.slug,
                            'product_name': product.name,
                            'chunk_index': idx,
                            'char_len': len(chunk_text),
                        },
                    )
                    for idx, chunk_text in enumerate(chunks)
                ]
                KnowledgeChunk.objects.bulk_create(chunk_objs)

                KnowledgeRevision.objects.create(
                    document=doc,
                    version=doc.version,
                    action='published',
                    actor='RAG Ingestion Pipeline',
                    from_status='draft' if d_created else 'published',
                    to_status='published',
                    notes=f"Ingested {len(chunk_objs)} semantic chunks from {spec['filename']}",
                    content_checksum=checksum,
                )

            total_docs += 1
            total_chunks += len(chunk_objs)
            self.stdout.write(
                self.style.SUCCESS(
                    f"[{'CREATED' if d_created else 'UPDATED'}] {spec['doc_title']} -> {len(chunk_objs)} chunks"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"\nRAG ingestion complete: {total_docs} documents, {total_chunks} chunks published."
            )
        )
