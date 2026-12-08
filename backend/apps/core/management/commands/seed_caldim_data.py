import os
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.products.models import Product, ProductCapability, ProductMedia
from apps.knowledge.models import KnowledgeDocument, KnowledgeChunk
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.consultations.models import ConsultationState, DiagnosticFinding, PainPoint
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.proposals.models import GeneratedProposal
from apps.staff.models import StaffAssignment, FollowUpTask
from apps.notifications.models import EmailNotification

class Command(BaseCommand):
    help = 'Seeds verified CALDIM products, knowledge base, expo days, and realistic sample analytics.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding CAL SmartAssist foundation data..."))

        # 1. Expo Event & 5 Days
        event, _ = ExpoEvent.objects.get_or_create(
            slug='psg-alumni-expo-2026',
            defaults={
                'name': 'PSG Technology & Innovation Expo 2026',
                'booth_number': 'B45',
                'description': 'Premier Industrial Technology Exhibition at PSG College of Technology, Coimbatore',
                'is_active': True,
                'start_date': date(2026, 12, 8),
                'end_date': date(2026, 12, 12),
            }
        )

        day_themes = [
            (1, 'Industrial Automation & Smart Operations', True),
            (2, 'Warehouse Digital Twins & Supply Chain Execution', False),
            (3, 'Workforce Empowerment, Attendance & Geofenced Payroll', False),
            (4, 'Predictive Asset Maintenance & Industrial Vision AI', False),
            (5, 'Enterprise Transformation & Collaborative Solutions', False),
        ]

        for d_num, theme, is_cur in day_themes:
            ExpoEventDay.objects.update_or_create(
                event=event,
                day_number=d_num,
                defaults={
                    'theme': theme,
                    'is_current': is_cur,
                    'date': date(2026, 12, 8) + timedelta(days=d_num - 1)
                }
            )
        self.stdout.write(self.style.SUCCESS(f"[OK] Seeded Expo Event: {event.name} with 5 dynamic days"))

        # 2. Products & Verified Capabilities
        products_data = [
            {
                'name': 'CAL Logistics (WMS + TMS)',
                'slug': 'cal-logistics',
                'category': 'Supply Chain & Logistics',
                'tagline': 'Integrated Warehouse Management, 3D Digital Twin & Fleet Transport',
                'description': 'Combines Warehouse Management (WMS), Transportation Management (TMS), and Fleet Operations into a single unified platform. Features real-time 3D warehouse visualization, material traceability by heat and batch numbers, and GPS route optimization.',
                'industries': ['Manufacturing', 'Textiles', 'Automotive', 'Steel & Metals', 'Logistics & 3PL', 'FMCG'],
                'supported_problems': ['Manual stock audits', 'Inbound QC lag', 'Mishandled pick lists', 'Fleet dispatch delays'],
                'client_references': ['Coimbatore Automotive Spares', 'Roots Multiclean Ltd', 'PSG Industrial Institute'],
                'website_url': 'https://caldimproducts.com/products/callogistic',
                'demo_url': 'https://demo.caldimengg.in/wms',
                'display_order': 1,
                'capabilities': [
                    ('3D Warehouse Digital Twin', 'Interactive warehouse visualization with 3D isometric and 2D blueprint views, real-time rack/bin status.', True, 'WebGL browser support recommended'),
                    ('Material Traceability', 'Tracks batches, heat numbers, and serial numbers from gate receiving through dispatch.', True, ''),
                    ('Quality Control & QC Hold', 'Automatic hold state on newly received goods until laboratory inspection approval.', True, ''),
                    ('Warehouse Execution & Picking', 'Dynamic wave picking, zone picking, and RF terminal handling unit workflows.', True, ''),
                    ('TMS & GPS Fleet Tracking', 'Vehicle & driver assignment, live geofence tracking, automated dispatch execution.', True, '')
                ]
            },
            {
                'name': 'CALems (Enterprise Management Suite)',
                'slug': 'calems',
                'category': 'Workforce & Human Capital',
                'tagline': 'Complete Enterprise Suite with GPS Geofencing, Workflow DAG & LERA AI',
                'description': 'Modular enterprise hub encompassing GPS-polygon attendance punch, shift rotation, timesheets, CTC payroll calculation, automated expense fraud scanning, alumni self-service, and the LERA conversational AI co-pilot.',
                'industries': ['IT & Services', 'Manufacturing', 'Healthcare', 'Engineering Consulting', 'Education'],
                'supported_problems': ['Buddy-punching', 'Complex rotational shifts', 'Manual payslip generation', 'Lost alumni documents'],
                'client_references': ['Sri Krishna Engineering', 'Lakshmi Machine Works Ecosystem', 'Bimetal Bearings'],
                'website_url': 'https://caldimengg.in/solutions/calems',
                'demo_url': 'https://demo.caldimengg.in/ems',
                'display_order': 2,
                'capabilities': [
                    ('Attendance & GPS Geofencing', '100m office polygon boundary validation on mobile, biometric clock-in, late check-in analytics.', True, ''),
                    ('Shift & 24/7 Roster Management', 'Rotational morning/afternoon/night shifts with peer-swap workflow and lead approval.', True, ''),
                    ('Dynamic CTC & Automated Payroll', 'Loss of Pay (LOP) calculations, statutory PF/ESI/PT deductions, password-protected PDF payslips.', True, ''),
                    ('Visual Workflow Studio (DAG)', 'No-code drag-and-drop approval pipeline builder with branching conditions and manager gates.', True, ''),
                    ('LERA AI Co-Pilot', '24/7 policy RAG assistant with Human-in-the-Loop governance before database actions.', True, '')
                ]
            },
            {
                'name': 'CALTIMS',
                'slug': 'caltims',
                'category': 'Workforce Management',
                'tagline': 'Industrial Time & Attendance Management System',
                'description': 'Purpose-built industrial attendance capture system supporting harsh factory floor biometric readers, multi-contractor labor tracking, and overtime authorization.',
                'industries': ['Foundries', 'Textiles', 'Heavy Machinery', 'Construction'],
                'supported_problems': ['Contractor labor reconciliation', 'Overtime disputes', 'Shift handovers'],
                'client_references': ['Textool Machinery', 'Premier Mills'],
                'website_url': 'https://caldimproducts.com/products/caltims',
                'demo_url': 'https://demo.caldimengg.in/caltims',
                'display_order': 3,
                'capabilities': [
                    ('Contractor Labor Roster', 'Multi-contractor muster roll verification with daily gate-pass generation.', True, ''),
                    ('Overtime Verification Engine', 'Configurable pre-approved and post-shift overtime validation against line output.', True, '')
                ]
            },
            {
                'name': 'CALBUY',
                'slug': 'calbuy',
                'category': 'Procurement & Vendor Management',
                'tagline': 'Strategic Direct & Indirect Sourcing Platform',
                'description': 'Automates purchase requisitions, RFQ floatation, comparative quote evaluation, vendor rating, and PO creation with multi-level budget sign-offs.',
                'industries': ['Engineering & EPC', 'Chemical Processing', 'Consumer Goods'],
                'supported_problems': ['Rogue purchasing', 'Delayed RFQ approvals', 'Supplier quality discrepancies'],
                'client_references': ['Shanthi Gears Suppliers', 'ELGi Equipments Ecosystem'],
                'website_url': 'https://caldimproducts.com/products/calbuy',
                'demo_url': 'https://demo.caldimengg.in/calbuy',
                'display_order': 4,
                'capabilities': [
                    ('RFQ & Comparative Matrix', 'Side-by-side technical and commercial quote analysis with lowest-landed-cost computation.', True, ''),
                    ('Supplier Scorecard', 'Automated vendor rating on delivery timeliness, rejected PPM, and price adherence.', True, '')
                ]
            },
            {
                'name': 'CAL Asset Management',
                'slug': 'asset-management',
                'category': 'Asset Management & Plant Operations',
                'tagline': 'Enterprise Equipment Lifecycle, 7-Stage DAG Approval Matrix & Asset Tracking Portal',
                'description': 'Enterprise-grade asset management and equipment operations platform. Digitizes, orchestrates, and monitors the end-to-end lifecycle of production assets, equipment maintenance, and material handling requests across multi-facility operations.',
                'industries': ['Automotive & Two-Wheelers', 'Discrete Manufacturing', 'Heavy Engineering', 'Industrial Machinery', 'Plant Engineering & Tooling'],
                'supported_problems': ['Physical asset tagging discrepancies', 'Multi-plant equipment approval bottlenecks', 'Unverified CAD drawings', 'Vendor capacity bottlenecks'],
                'client_references': ['TVS Motor Company – Hosur Plant 1, 2, 3', 'TVS Motor Company – Mysore', 'TVS Motor Company – Nalagarh'],
                'website_url': 'https://caldimproducts.com/products/assetmanagement',
                'demo_url': 'https://demo.caldimengg.in/assetmanagement',
                'display_order': 5,
                'capabilities': [
                    ('Physical Asset Tagging & Equipment Lifecycle Management', 'Sequential physical asset tagging (ASSEST/TVS/XXX) and sign-off certificates.', True, ''),
                    ('Enterprise 7-Stage DAG Workflow Approval Matrix', 'Graph-driven finite state machine with role-isolated queues across 7 manufacturing stages.', True, ''),
                    ('Visual Workflow Studio (XYFlow / React Flow DAG)', 'Web-based drag-and-drop workflow canvas with 8 node types and versioned publishing.', True, ''),
                    ('Technical Quality Review & 10-Point SOP Checklist Engine', 'Automated 10-point SOP audit checklist during Checker review with >= 7/10 threshold enforcement.', True, ''),
                    ('Secure 5-Stage CAD File Upload Pipeline & ClamAV Antivirus', 'Zero-trust quarantine pipeline with magic byte inspection and local ClamAV scanning for 2D/3D CAD models.', True, ''),
                    ('Predictive Lead Time Estimation & Rule-Based AI Engine', 'Multi-parameter lead time calculation with 30-95% confidence scoring.', True, ''),
                    ('Vendor Registry, Capacity Loading & Monthly QCD Scoring', 'Live vendor workload distribution, capacity gap tracking, and composite Quality-Cost-Delivery scoring.', True, ''),
                    ('Equipment Request Lifecycle & Asset Bridging', 'Multi-plant capture across 7 request types with automated alphanumeric ID tracking.', True, '')
                ]
            }
        ]

        for p_info in products_data:
            caps = p_info.pop('capabilities')
            prod, _ = Product.objects.update_or_create(slug=p_info['slug'], defaults=p_info)
            for cap_name, cap_desc, cap_ver, cap_lim in caps:
                ProductCapability.objects.update_or_create(
                    product=prod,
                    name=cap_name,
                    defaults={'description': cap_desc, 'is_verified': cap_ver, 'limitations': cap_lim}
                )
            # Add demo screenshot/video media
            ProductMedia.objects.get_or_create(
                product=prod,
                title=f"{prod.name} Architecture Diagram",
                defaults={'media_type': 'image', 'url': f"/assets/products/{prod.slug}-preview.png", 'is_approved': True}
            )

        self.stdout.write(self.style.SUCCESS(f"[OK] Seeded {len(products_data)} CALDIM products and capabilities"))

        # 3. Ingest knowledge documents from PROJECT directory and local files
        from django.core.management import call_command
        try:
            call_command('ingest_project_knowledge')
            self.stdout.write(self.style.SUCCESS("[OK] Ingested all PROJECT directory documents into RAG knowledge base"))
        except Exception as e:
            self.stdout.write(self.style.WARNING(f"Note on project knowledge ingestion: {e}"))

        # 4. Seed realistic exhibition visitors across Expo Days for Command Center Analytics
        sample_visitors = [
            ("Ramesh Sundaram", "Kovai Heavy Pumps Ltd", "Manufacturing", "Plant Operations Director", "+919842100111", "ramesh@kovaipumps.com", 1),
            ("Priya Natarajan", "Sri Balaji Textiles & Knits", "Textiles", "General Manager - Operations", "+919842100222", "priya@balajitex.in", 1),
            ("Arunachalam K.", "Southern Foundry & Die Castings", "Automotive", "Managing Director", "+919842100333", "arun@sfoundry.com", 2),
            ("Divya Chandran", "Technocraft Automation", "Engineering Consulting", "Vice President - Technology", "+919842100444", "divya@technocraft.co", 2),
            ("Venkatesh S.", "Apex Pharma Logistics", "Logistics & 3PL", "Supply Chain Head", "+919842100555", "venkat@apexlogistics.in", 3),
            ("Kavitha Meenakshi", "Coimbatore Precision Tools", "Manufacturing", "CEO", "+919842100666", "kavitha@cptools.com", 3),
        ]

        day1 = ExpoEventDay.objects.filter(day_number=1).first()
        day2 = ExpoEventDay.objects.filter(day_number=2).first()
        day3 = ExpoEventDay.objects.filter(day_number=3).first()

        for name, comp, ind, desig, phone, email, d_num in sample_visitors:
            vis, _ = Visitor.objects.get_or_create(
                full_name=name,
                company_name=comp,
                defaults={'industry': ind, 'designation': desig}
            )
            VisitorIdentity.objects.get_or_create(visitor=vis, identity_type='mobile', defaults={'identity_value': phone, 'is_verified': True})
            VisitorIdentity.objects.get_or_create(visitor=vis, identity_type='email', defaults={'identity_value': email, 'is_verified': True})
            VisitorConsent.objects.get_or_create(visitor=vis, consent_type='data_storage', defaults={'is_granted': True})
            VisitorConsent.objects.get_or_create(visitor=vis, consent_type='email_summary', defaults={'is_granted': True})

            # Create sessions
            cur_day = day1 if d_num == 1 else (day2 if d_num == 2 else day3)
            sess, _ = VisitorSession.objects.get_or_create(
                visitor=vis,
                expo_event=event,
                expo_day=cur_day,
                defaults={'is_active': False, 'is_kiosk_cleared': True}
            )

            # Create sample conversation & recommendation
            conv, _ = Conversation.objects.get_or_create(
                visitor=vis,
                session=sess,
                defaults={'title': f"Consultation on {comp} Operations", 'status': 'completed', 'topic_summary': f"Bottlenecks in {ind} workflow"}
            )
            
            # Recommendation
            prod_match = next((p for p in Product.objects.all() if ind.lower() in [i.lower() for i in p.industries]), Product.objects.first())
            ProductRecommendation.objects.get_or_create(
                conversation=conv,
                product=prod_match,
                defaults={
                    'product_name': prod_match.name,
                    'fit_classification': 'direct_fit',
                    'rationale': f"Verified capabilities in {prod_match.name} address {ind} bottlenecks at {comp}.",
                    'evidence_points': ['High operational alignment', 'Proven industry adoption'],
                    'requires_staff_review': False
                }
            )

            # Sample Proposal
            GeneratedProposal.objects.get_or_create(
                conversation=conv,
                visitor=vis,
                defaults={
                    'title': f"CALDIM Solution Architecture — {comp}",
                    'executive_summary': f"Strategic assessment and technology roadmap for {comp}.",
                    'business_problem': f"Manual processing bottlenecks in {ind}.",
                    'proposed_solution': f"Implementation of {prod_match.name}.",
                    'caldim_fit_summary': "Direct fit with verified capabilities.",
                    'estimated_tco': "₹2,40,000",
                    'estimated_roi': "~5 Months"
                }
            )

        # Make one of the visitors a verified returning visitor (Ramesh Sundaram returns on Day 2)
        ramesh = Visitor.objects.filter(full_name="Ramesh Sundaram").first()
        if ramesh and day2:
            VisitorSession.objects.get_or_create(
                visitor=ramesh,
                expo_event=event,
                expo_day=day2,
                defaults={'is_active': False, 'is_kiosk_cleared': True}
            )

        self.stdout.write(self.style.SUCCESS("[OK] Seeded realistic Expo Visitors, Sessions, and Recommendations across Days 1-3"))
        self.stdout.write(self.style.SUCCESS("CAL SmartAssist database successfully initialized!"))
