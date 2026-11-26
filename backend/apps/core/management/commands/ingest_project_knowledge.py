import os
import re
from pathlib import Path
from django.core.management.base import BaseCommand
from apps.products.models import Product, ProductCapability, ProductMedia
from apps.knowledge.models import KnowledgeDocument, KnowledgeChunk

try:
    import pypdf
except ImportError:
    pypdf = None


def semantic_chunk_text(text: str, chunk_size: int = 800, overlap: int = 120, max_chunk: int = 1200) -> list:
    """
    Splits document text into clean, context-preserving chunks.
    Prefers splitting on Markdown headings or double newlines when possible.
    """
    if not text:
        return []

    # Try splitting by markdown headings or paragraphs
    sections = re.split(r'\n(?=#{1,4}\s+|\d+\.\s+|[A-Z\s]{4,}:)', text)
    chunks = []

    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue

        if len(sec) <= max_chunk:
            chunks.append(sec)
        else:
            # Sub-chunk longer sections with sliding window
            start = 0
            while start < len(sec):
                end = start + chunk_size
                if end < len(sec):
                    # Try to break at nearest period, question mark, or newline
                    break_point = sec.rfind('\n', start + chunk_size // 2, end)
                    if break_point == -1:
                        break_point = sec.rfind('. ', start + chunk_size // 2, end)
                    if break_point != -1 and break_point > start:
                        end = break_point + 1

                chunk_slice = sec[start:end].strip()
                if chunk_slice:
                    chunks.append(chunk_slice)
                start += (chunk_size - overlap)
                if end >= len(sec):
                    break

    return chunks


class Command(BaseCommand):
    help = 'Ingests all CALDIM project documents from the PROJECT directory into RAG knowledge bases.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("=== Ingesting CALDIM Projects into RAG Knowledge Base ==="))

        from django.conf import settings
        project_dir = settings.BASE_DIR.parent / 'PROJECT'
        if not project_dir.exists():
            project_dir = settings.BASE_DIR / 'PROJECT'

        if not project_dir.exists():
            self.stdout.write(self.style.ERROR(f"Directory not found: {project_dir}"))
            return

        projects_specs = [
            {
                'filename': 'TVS_PED_SYSTEM_ARCHITECTURE.md',
                'file_type': 'md',
                'doc_title': 'CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal',
                'product': {
                    'name': 'CAL Asset Management',
                    'slug': 'asset-management',
                    'category': 'Asset Management & Plant Operations',
                    'tagline': 'Enterprise Equipment Lifecycle, 7-Stage DAG Approval Matrix & Asset Tracking Portal',
                    'description': (
                        'Enterprise-grade asset management and equipment operations platform. '
                        'Digitizes, orchestrates, and monitors the end-to-end lifecycle of production assets, equipment maintenance, and material handling requests '
                        'across multi-facility manufacturing operations (Hosur Plant 1, Hosur Plant 2, Hosur Plant 3, Mysore, and Nalagarh). '
                        'Features a strict 7-stage manufacturing approval matrix, visual DAG workflow engine with 8 node primitives, '
                        '10-point SOP engineering audit, 5-stage secure CAD file quarantine with ClamAV virus scanning, '
                        'predictive lead-time estimation, vendor capacity loading, and vendor Quality-Cost-Delivery (QCD) scoring.'
                    ),
                    'industries': [
                        'Automotive & Two-Wheelers',
                        'Discrete Manufacturing',
                        'Heavy Engineering',
                        'Industrial Machinery',
                        'Plant Engineering & Tooling'
                    ],
                    'supported_problems': [
                        'Physical asset tagging and inventory discrepancies',
                        'Multi-plant equipment approval bottlenecks',
                        'Unverified CAD drawings and ergonomics defects',
                        'Vendor capacity overload and missed milestones',
                        'Uncalibrated equipment lead times',
                        'Fragmented paper-based equipment tracking'
                    ],
                    'client_references': [
                        'TVS Motor Company – Hosur Plant 1, 2 & 3',
                        'TVS Motor Company – Mysore Facility',
                        'TVS Motor Company – Nalagarh Facility'
                    ],
                    'website_url': 'https://caldimproducts.com/products/assetmanagement',
                    'demo_url': 'https://demo.caldimengg.in/assetmanagement',
                    'display_order': 5,
                    'capabilities': [
                        ('Physical Asset Tagging & Equipment Lifecycle Management',
                         'Sequential physical asset tagging (ASSEST/TVS/XXX), digital sign-off certificates, as-built CAD drawing storage, and multi-plant line tracking.', True, ''),
                        ('Enterprise 7-Stage DAG Workflow Approval Matrix',
                         'Graph-driven finite state machine with role-isolated queues across Requester, L1 Approver, PED Engineer, Designer, Quality Checker, and Final Approver.', True, ''),
                        ('Visual Workflow Studio (XYFlow / React Flow DAG)',
                         'Web-based drag-and-drop workflow canvas with 8 node types (Trigger, Human Task, Routing, Action, Communication, Logic, SLA, End), versioned publishing, and rollback.', True, ''),
                        ('Technical Quality Review & 10-Point SOP Checklist Engine',
                         'Automated 10-point SOP audit checklist during Checker review covering ergonomics, structural integrity, load capacities, and safety clearances with >= 7/10 threshold enforcement.', True, ''),
                        ('Secure 5-Stage CAD File Upload Pipeline & ClamAV Antivirus',
                         'Zero-trust quarantine pipeline with magic byte inspection (file-type), local ClamAV daemon scanning, and isolated storage for confidential 2D/3D CAD models (DWG, DXF, STP, STEP, IGES).', True, ''),
                        ('Predictive Lead Time Estimation & Rule-Based AI Engine',
                         'Multi-parameter lead time calculation evaluating request type, plant logistics offsets (Hosur/Mysore/Nalagarh), and Design Library similarity matching with 30-95% confidence scoring.', True, ''),
                        ('Vendor Registry, Capacity Loading & Monthly QCD Scoring',
                         'Live vendor workload distribution across project phases, capacity gap tracking, and composite Quality, Cost, Delivery (QCD) scoring with trend analytics.', True, ''),
                        ('Equipment Request Lifecycle & Asset Bridging',
                         'Multi-plant capture across 7 request types (New Project, Modification, Replacement, Upgrade, Refresh, Capacity, Special Improvements) with automated alphanumeric ID tracking and direct bridging to Asset Registry.', True, '')
                    ]
                }
            },
            {
                'filename': 'AI_BEAUTY_CONSULTANT.md',
                'file_type': 'md',
                'doc_title': 'AI Beauty Consultant — Enterprise System Architecture & Knowledge Base',
                'product': {
                    'name': 'AI Beauty Consultant',
                    'slug': 'ai-beauty-consultant',
                    'category': 'Computer Vision AI & Salon Commerce',
                    'tagline': 'Intelligent Computer Vision Skincare Diagnostics & B2B Salon Marketplace',
                    'description': (
                        'Enterprise-grade multi-tenant computer vision diagnostics and beauty commerce platform. '
                        'Unifies 468-point 3D facial mesh diagnostics, personalized algorithmic skincare regimens, '
                        'virtual makeover AR, two-sided salon marketplace with predictive no-show ML, B2B partner operations, '
                        'and dynamic Model Memory Guard architecture.'
                    ),
                    'industries': ['Beauty & Wellness', 'Dermatology & Skincare', 'Salons & Spas', 'Retail Cosmetics', 'E-Commerce'],
                    'supported_problems': [
                        'Subjective skin evaluation',
                        'High salon appointment no-shows',
                        'Inefficient staff scheduling',
                        'Disconnected retail and salon operations',
                        'Lack of ingredient conflict checking'
                    ],
                    'client_references': ['VLCC Partner Network', 'Naturals Salon Franchise', 'Kaya Skin Clinic Ecosystem'],
                    'website_url': 'https://caldimengg.in/solutions/ai-beauty-consultant',
                    'demo_url': 'https://demo.caldimengg.in/beauty',
                    'display_order': 7,
                    'capabilities': [
                        ('468-Point 3D Face Mesh & Multi-Spectral Skin Diagnostics',
                         'MediaPipe landmark geometry, LAB color space K-Means clustering, HSV Value CLAHE luminance ratios, evaluating 8 diagnostic metrics: acne, sebum, pores, wrinkles, pigmentation, hydration, elasticity, and redness.', True, ''),
                        ('Model Memory Guard & Dynamic Fallback Engine',
                         'Graceful OOM protection falling back from DenseNet/EfficientNet to high-precision classical CV under memory constraints (< 1GB RAM) with zero downtime.', True, ''),
                        ('Virtual Try-On & Digital Makeover Studio',
                         'Real-time Canvas-based AR rendering for lipstick, blush, eyeshadow, and foundation shades.', True, ''),
                        ('Ingredient Safety & Conflict Scanner (OCR)',
                         'Tesseract OCR ingredient list extraction, comedogenic rating, chemical conflict detection, and personalized allergen alerts.', True, ''),
                        ('B2B Salon Marketplace & Smart Slot Locking Engine',
                         'Atomic 10-minute hold slot reservations, automated waitlist escalation, staff attendance & commission tracking.', True, ''),
                        ('Predictive No-Show ML Engine',
                         'XGBoost/LightGBM risk scoring based on weather, booking lead time, past cancellation history with targeted SMS/WhatsApp deposit prompts.', True, '')
                    ]
                }
            },
            {
                'filename': 'calcart.md',
                'file_type': 'md',
                'doc_title': 'Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base',
                'product': {
                    'name': 'Cal Cart',
                    'slug': 'calcart',
                    'category': 'Digital Retail & Modular Commerce',
                    'tagline': 'Multi-Tenant Modular Commerce, Inventory & Statutory GST Billing Engine',
                    'description': (
                        'Multi-tenant modular e-commerce engine bridging merchant store administration with high-conversion consumer storefronts. '
                        'Features concurrency-safe inventory allocation, statutory Indian GST compliance with legal invoice sequencing, '
                        'cryptographic Razorpay payment workflows, double-entry stored-value ledgers, and automated reverse logistics.'
                    ),
                    'industries': ['Retail & D2C', 'Consumer Brands', 'Apparel & Fashion', 'Electronics', 'Omnichannel Retail'],
                    'supported_problems': [
                        'Overselling during flash sales',
                        'Complex GST invoicing errors',
                        'Payment reconciliation discrepancies',
                        'Messy return and refund flows',
                        'Multi-tenant custom domain configuration'
                    ],
                    'client_references': ['Coimbatore Direct Brands', 'Tirupur Apparel Consortium', 'South India Retail Network'],
                    'website_url': 'https://caldimengg.in/solutions/calcart',
                    'demo_url': 'https://demo.caldimengg.in/calcart',
                    'display_order': 8,
                    'capabilities': [
                        ('Concurrency-Safe Inventory & Stock Reservation',
                         'PostgreSQL advisory locks and SELECT FOR UPDATE preventing overselling during flash sales and high-concurrency checkouts.', True, ''),
                        ('Indian Statutory GST & Fiscal Invoicing Engine',
                         'Automatic CGST, SGST, IGST tax breakdown with 4/6/8-digit HSN code resolution and legal sequential invoice numbers.', True, ''),
                        ('Multi-Tenant Store Engine & Two-Phase Custom Domains',
                         'Subdomain routing and automated CNAME/TXT challenge verification with SSL provisioning and tenant isolation.', True, ''),
                        ('Double-Entry Stored-Value Financial Ledgers',
                         'Append-only immutable gift card and store credit ledgers with cryptographic transaction audit trails.', True, ''),
                        ('Reverse Logistics & Return Lifecycle FSM',
                         'Structured return authorization, depot inspection grading, automated exchange order generation, and refund gateway dispatch.', True, ''),
                        ('Razorpay Cryptographic Payment Pipeline',
                         'HMAC-SHA256 signature verification, idempotent webhook processing, auto-refunds on failure.', True, '')
                    ]
                }
            },
            {
                'filename': 'CALRIMS.md',
                'file_type': 'md',
                'doc_title': 'CALRIMS — AI-Powered Talent Acquisition & Recruitment Operating System',
                'product': {
                    'name': 'CALRIMS',
                    'slug': 'calrims',
                    'category': 'Human Capital & Talent Acquisition',
                    'tagline': 'AI-Powered Talent Acquisition, Proctoring & Recruitment OS',
                    'description': (
                        'End-to-end multi-tenant AI hiring automation platform automating talent pipelines from job requisition and multi-channel resume parsing '
                        'to AI-powered multi-stage video/audio interviews, sandboxed coding evaluations, proctoring anomaly detection, and automated employee onboarding with digital ID cards.'
                    ),
                    'industries': ['IT & Software Services', 'Engineering & R&D', 'BFSI & Fintech', 'BPO & Shared Services', 'Enterprise Manufacturing'],
                    'supported_problems': [
                        'Manual resume screening bottleneck',
                        'Interview scheduling friction',
                        'Proxy interview fraud and cheating',
                        'Slow offer release cycles',
                        'Disorganized applicant onboarding'
                    ],
                    'client_references': ['TechForge Solutions', 'Apex Engineering Services', 'PSG Tech Alumni Ventures'],
                    'website_url': 'https://caldimproducts.com/products/calrims',
                    'demo_url': 'https://demo.caldimengg.in/calrims',
                    'display_order': 9,
                    'capabilities': [
                        ('AI Resume Parsing & Multi-Dimensional Screening',
                         'Deep parsing extracting skills, experience, education, scoring fit against job descriptions with zero recruiter bias.', True, ''),
                        ('Live AI Multi-Stage Interview & Proctoring Room',
                         'Conversational AI interview agent evaluating aptitude, technical depth, behavioral scenarios with real-time face/audio tab-switch proctoring.', True, ''),
                        ('Sandboxed Multi-Language Coding Execution Engine',
                         'Isolated Docker/subprocess sandbox supporting Python, Java, C++, Node.js with test case verification and complexity analysis.', True, ''),
                        ('Automated Offer Letter & Dynamic Template Pipeline',
                         'Configurable HTML offer templates with digital signature workflows and compensation breakdown.', True, ''),
                        ('Digital Onboarding & Employee ID Card Generator',
                         'Self-service document upload, automated photo capture, high-fidelity PDF employee ID card generation with QR verification.', True, '')
                    ]
                }
            },
            {
                'filename': 'CALTIMS_Comprehensive_Report.md',
                'file_type': 'md',
                'doc_title': 'CALTIMS — Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS',
                'product': {
                    'name': 'CALTIMS',
                    'slug': 'caltims',
                    'category': 'Workforce & Industrial Operating System',
                    'tagline': 'Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS',
                    'description': (
                        'Enterprise-grade multi-tenant workforce management and payroll operating system supporting both Private Enterprises (CTC compensation) '
                        'and Public Sector / Autonomous Government Institutions (VII Central Pay Commission 18-Level Pay Matrix). '
                        'Unifies biometric geofencing, project timesheets, Indian income tax withholding, and retrospective arrears.'
                    ),
                    'industries': ['Foundries & Heavy Machinery', 'Textiles & Spinning', 'Government & Autonomous Institutions', 'Automotive Manufacturing', 'Construction & Infrastructure'],
                    'supported_problems': [
                        'Buddy punching on factory floors',
                        'Multi-contractor labor reconciliation',
                        '7th CPC government pay matrix complexity',
                        'Overtime wage disputes',
                        'Retrospective arrears and DA calculations'
                    ],
                    'client_references': ['Textool Machinery', 'Premier Mills', 'Coimbatore District Industrial Hub', 'PSG Industrial Institute'],
                    'website_url': 'https://caldimproducts.com/products/caltims',
                    'demo_url': 'https://demo.caldimengg.in/caltims',
                    'display_order': 3,
                    'capabilities': [
                        ('Dual-Session Biometric Geofencing & Anti-Spoofing',
                         'Independent start/end day punches, live selfie anti-spoofing, Haversine GPS radius with cascading location policy and jitter filtering.', True, ''),
                        ('VII Central Pay Commission (VII CPC) Government Payroll',
                         '18-Level pay matrix, Dearness Allowance (DA), House Rent Allowance (HRA) classifications X/Y/Z, NPA, and Transport Allowance.', True, ''),
                        ('Core Corporate CTC Payroll & Retrospective Arrears',
                         'Configurable earnings/deductions, Loss of Pay (LOP), retrospective salary increments with automated arrears generation.', True, ''),
                        ('Indian Statutory Tax & Enterprise TDS Engine',
                         'TRACES integration, Form 16 Part A/B generation, 24Q quarterly filing validation, Old vs New tax regime computation.', True, ''),
                        ('Timesheet Management & Dynamic Shift Rostering',
                         'Project time tracking with manager approval gates, rotational 24/7 shifts with peer-swapping workflows.', True, ''),
                        ('Multi-Department Exit Clearance & Gratuity Calculation',
                         'Statutory gratuity formula computation, IT/Admin/HR asset sign-off, automated Full and Final (F&F) settlement.', True, '')
                    ]
                }
            },
            {
                'filename': 'CALems_Knowledge_Base.pdf',
                'file_type': 'pdf',
                'doc_title': 'CALems — Enterprise Master Blueprint & Employee Lifecycle Suite',
                'product': {
                    'name': 'CALems (Enterprise Management Suite)',
                    'slug': 'calems',
                    'category': 'Workforce & Human Capital',
                    'tagline': 'Complete Enterprise Employee Lifecycle Suite with GPS Geofencing, Workflow DAG & LERA AI',
                    'description': (
                        'Modular enterprise employee lifecycle and operations hub encompassing GPS-polygon attendance punch, shift rotation, '
                        'timesheets, CTC payroll calculation, automated expense fraud scanning, alumni self-service, and the LERA conversational AI co-pilot.'
                    ),
                    'industries': ['IT & Services', 'Manufacturing', 'Healthcare', 'Engineering Consulting', 'Education', 'Textiles'],
                    'supported_problems': [
                        'Buddy-punching',
                        'Complex rotational shifts',
                        'Manual payslip generation',
                        'Lost alumni documents',
                        'Unmonitored desk presence'
                    ],
                    'client_references': ['Sri Krishna Engineering', 'Lakshmi Machine Works Ecosystem', 'Bimetal Bearings'],
                    'website_url': 'https://caldimengg.in/solutions/calems',
                    'demo_url': 'https://demo.caldimengg.in/ems',
                    'display_order': 2,
                    'capabilities': [
                        ('Core Employee Management & Digital Profile (Employee360)',
                         'Centralized master data repository, statutory identifiers (PAN, UAN, ESI), and document locker.', True, ''),
                        ('Live Attendance, Biometrics & Shift Management',
                         'Polygon GPS geofence validation, biometric clock-in, and rotational 24/7 rosters.', True, ''),
                        ('Visual Workflow Studio (DAG)',
                         'No-code drag-and-drop approval pipeline builder with branching conditions and manager gates.', True, ''),
                        ('LERA AI Co-Pilot',
                         '24/7 policy RAG assistant with Human-in-the-Loop governance before database actions.', True, ''),
                        ('Office360, Live Presence & Desk Geo-Monitoring',
                         'Real-time floor presence, desk geo-fencing, and live occupancy telemetry.', True, ''),
                        ('AI Anomaly & Suspicious Activity Detection Engine',
                         'Detects suspicious muster-roll changes, irregular punch clusters, and anomalous expense claims.', True, '')
                    ]
                }
            },
            {
                'filename': 'Logistics Doc.pdf',
                'file_type': 'pdf',
                'doc_title': 'CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center',
                'product': {
                    'name': 'CAL Logistics (WMS + TMS)',
                    'slug': 'cal-logistics',
                    'category': 'Supply Chain & Logistics',
                    'tagline': 'Integrated Warehouse Management, 3D Digital Twin & Fleet Transport',
                    'description': (
                        'Event-driven Warehouse Management System and Supply-Chain Execution Command Center purpose-built for high-velocity '
                        'manufacturing hubs, automotive casting facilities, distribution centers, and 3PL networks. '
                        'Unifies 3D spatial digital twin, gate OCR, weighbridge gross/tare capture, QC metallurgical hold, and fleet GPS telematics.'
                    ),
                    'industries': ['Manufacturing', 'Textiles', 'Automotive', 'Steel & Metals', 'Logistics & 3PL', 'FMCG'],
                    'supported_problems': [
                        'Manual stock audits',
                        'Inbound QC lag',
                        'Mishandled pick lists',
                        'Fleet dispatch delays',
                        'Rack capacity overload'
                    ],
                    'client_references': ['Coimbatore Automotive Spares', 'Roots Multiclean Ltd', 'PSG Industrial Institute'],
                    'website_url': 'https://caldimproducts.com/products/callogistic',
                    'demo_url': 'https://demo.caldimengg.in/wms',
                    'display_order': 1,
                    'capabilities': [
                        ('Multi-Facility Warehouse Structuring & 3D Spatial Digital Twin',
                         'Interactive Three.js 3D twin converting physical layouts into 3D aisles, high-bay racks, bins, with real-time overload variance warnings.', True, 'WebGL browser support recommended'),
                        ('Fleet, Transportation & GPS Telematics',
                         'Vehicle asset registry, driver compliance, real-time GPS telematics map, road speed, ETA, fuel telemetry, and route history.', True, ''),
                        ('Gate Management, Dock Scheduling & Digital Token System',
                         'Security gate OCR/ANPR, pre-booked dock appointments, yard dwell time analytics.', True, ''),
                        ('Receiving, Weighbridge Integration & Advance Ship Notices (ASN)',
                         'Digital weighbridge gross/tare capture, ASN reconciliation, discrepancy claims.', True, ''),
                        ('QC Hold, Laboratory Sampling & Heat-Number Traceability',
                         'Automated hold on raw materials, metallurgical lab testing, heat/heat-lot traceability from gate through dispatch.', True, ''),
                        ('Dynamic Putaway Logic & Directed Pick Execution',
                         'Volume/turnover velocity putaway, dynamic wave picking, zone picking, and RF terminal handling unit workflows.', True, ''),
                        ('Outbound Staging, Dispatch Verification & E-Way Bill Integration',
                         'Barcode scan dispatch check, automated E-Way Bill generation, transport manifests.', True, '')
                    ]
                }
            }
        ]

        total_chunks = 0
        total_docs = 0

        for spec in projects_specs:
            file_path = project_dir / spec['filename']
            if not file_path.exists():
                self.stdout.write(self.style.WARNING(f"[SKIP] File not found: {file_path}"))
                continue

            self.stdout.write(f"\nProcessing {spec['filename']} -> {spec['product']['name']}...")

            # 1. Extract raw text
            raw_text = ''
            source_type = 'txt'
            if spec['file_type'] == 'md':
                raw_text = file_path.read_text(encoding='utf-8')
                source_type = 'txt'
            elif spec['file_type'] == 'pdf':
                source_type = 'pdf'
                if pypdf is not None:
                    try:
                        reader = pypdf.PdfReader(str(file_path))
                        pages_text = []
                        for idx, page in enumerate(reader.pages):
                            p_txt = page.extract_text() or ''
                            if p_txt.strip():
                                pages_text.append(f"--- Page {idx+1} ---\n{p_txt}")
                        raw_text = "\n\n".join(pages_text)
                    except Exception as e:
                        self.stdout.write(self.style.ERROR(f"Failed to parse PDF {file_path}: {e}"))
                        continue
                else:
                    self.stdout.write(self.style.ERROR("pypdf is not installed!"))
                    continue

            if not raw_text.strip():
                self.stdout.write(self.style.WARNING(f"Empty text extracted from {spec['filename']}"))
                continue

            # 2. Update or Create Product & Capabilities
            p_data = spec['product'].copy()
            capabilities = p_data.pop('capabilities', [])
            slug = p_data.pop('slug')

            product, created = Product.objects.update_or_create(
                slug=slug,
                defaults={
                    **p_data,
                    'status': 'approved',
                    'maturity': 'ga'
                }
            )
            action_prod = "Created" if created else "Updated"
            self.stdout.write(self.style.SUCCESS(f"  [OK] {action_prod} Product: {product.name} ({product.slug})"))

            # Update capabilities
            for cap_name, cap_desc, cap_ver, cap_lim in capabilities:
                ProductCapability.objects.update_or_create(
                    product=product,
                    name=cap_name,
                    defaults={
                        'description': cap_desc,
                        'is_verified': cap_ver,
                        'limitations': cap_lim
                    }
                )

            # Update Product Media placeholder if not exists
            ProductMedia.objects.get_or_create(
                product=product,
                title=f"{product.name} Architecture Diagram",
                defaults={
                    'media_type': 'image',
                    'url': f"/assets/products/{product.slug}-preview.png",
                    'is_approved': True
                }
            )

            # 3. Create or Update KnowledgeDocument
            doc, doc_created = KnowledgeDocument.objects.update_or_create(
                title=spec['doc_title'],
                defaults={
                    'product': product,
                    'source_type': source_type,
                    'raw_text': raw_text,
                    'status': 'published',  # ACTIVE FOR RAG!
                    'uploaded_by': 'CALDIM Project Sync',
                    'approved_by': 'Solution Lead'
                }
            )
            doc_action = "Created" if doc_created else "Updated"
            self.stdout.write(self.style.SUCCESS(f"  [OK] {doc_action} KnowledgeDocument: '{doc.title}' [status: published]"))

            # 4. Generate Semantic Chunks
            chunks = semantic_chunk_text(raw_text, chunk_size=800, overlap=120)
            # Remove old chunks to prevent duplicates
            doc.chunks.all().delete()

            chunk_objs = []
            for idx, c_text in enumerate(chunks):
                # Identify potential heading from first line of chunk
                first_line = c_text.split('\n')[0][:100].strip('# \t*')
                chunk_objs.append(
                    KnowledgeChunk(
                        document=doc,
                        chunk_index=idx,
                        chunk_text=c_text,
                        metadata={
                            'source': spec['filename'],
                            'product_slug': product.slug,
                            'product_name': product.name,
                            'heading': first_line,
                            'char_count': len(c_text)
                        }
                    )
                )

            KnowledgeChunk.objects.bulk_create(chunk_objs)
            self.stdout.write(self.style.SUCCESS(f"  [OK] Created {len(chunk_objs)} indexed chunks for {product.name}"))

            total_chunks += len(chunk_objs)
            total_docs += 1

        self.stdout.write(self.style.SUCCESS(
            f"\n=== Completed! Ingested {total_docs} documents with {total_chunks} total published chunks ==="
        ))
