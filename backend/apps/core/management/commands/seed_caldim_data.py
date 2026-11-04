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
        self.stdout.write(self.style.NOTICE("Seeding CALDIM IntelliSolve AI foundation data..."))

        # 1. Expo Event & 5 Days
        event, _ = ExpoEvent.objects.get_or_create(
            slug='psg-alumni-expo-2026',
            defaults={
                'name': 'PSG Alumni Expo 2026',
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
                'website_url': 'https://caldimengg.in/solutions/cal-logistics',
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
                'website_url': 'https://caldimengg.in/solutions/caltims',
                'demo_url': 'https://demo.caldimengg.in/caltims',
                'display_order': 3,
                'capabilities': [
                    ('Contractor Labor Roster', 'Multi-contractor muster roll verification with daily gate-pass generation.', True, ''),
                    ('Overtime Verification Engine', 'Configurable pre-approved and post-shift overtime validation against line output.', True, '')
                ]
            },
            {
                'name': 'CALTRACK',
                'slug': 'caltrack',
                'category': 'Asset & Maintenance',
                'tagline': 'Enterprise Asset Tracking & Preventive Maintenance',
                'description': 'Lifecycle management for industrial machinery, plant tools, dies, and calibration equipment with QR/RFID tagging and scheduled MTBF tracking.',
                'industries': ['Automotive Tier 1/2', 'Precision Machining', 'Aerospace Components'],
                'supported_problems': ['Unplanned machine breakdown', 'Overdue tool calibration', 'Lost tooling dies'],
                'client_references': ['Pricol Tier Suppliers', 'Craftsman Automation Partners'],
                'website_url': 'https://caldimengg.in/solutions/caltrack',
                'demo_url': 'https://demo.caldimengg.in/caltrack',
                'display_order': 4,
                'capabilities': [
                    ('Asset Lifecycle & QR Tagging', 'Unique QR and RFID asset passport with full service and breakdown history.', True, ''),
                    ('Preventive Maintenance Scheduler', 'Automated maintenance work-orders based on running hours and calendar triggers.', True, '')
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
                'website_url': 'https://caldimengg.in/solutions/calbuy',
                'demo_url': 'https://demo.caldimengg.in/calbuy',
                'display_order': 5,
                'capabilities': [
                    ('RFQ & Comparative Matrix', 'Side-by-side technical and commercial quote analysis with lowest-landed-cost computation.', True, ''),
                    ('Supplier Scorecard', 'Automated vendor rating on delivery timeliness, rejected PPM, and price adherence.', True, '')
                ]
            },
            {
                'name': 'Texora AI',
                'slug': 'texora-ai',
                'category': 'Industrial Vision AI',
                'tagline': 'High-Speed Automated Fabric & Defect Inspection',
                'description': 'Camera-based real-time defect detection for high-speed industrial lines. Identifies weaving flaws, surface blemishes, and dimensional anomalies.',
                'industries': ['Textiles & Spinning', 'Metal Extrusions', 'Plastics Injection Molding'],
                'supported_problems': ['Manual cloth inspection lag', 'High defect scrap rate', 'Late customer quality claims'],
                'client_references': ['KPR Mill Partners', 'Alok Industries Vendors'],
                'website_url': 'https://caldimengg.in/solutions/texora-ai',
                'demo_url': 'https://demo.caldimengg.in/texora',
                'display_order': 6,
                'capabilities': [
                    ('Real-Time Edge Defect Flagging', 'Sub-millisecond inference on high-speed industrial camera streams.', True, ''),
                    ('Defect Heatmap & Grade Classification', 'Automatic fabric roll grading (A/B/C) with defect coordinate coordinates.', True, '')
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

        # 3. Ingest knowledge documents from local files
        root_dir = Path(__file__).resolve().parent.parent.parent.parent.parent
        logistics_file = root_dir / 'callogisitic.txt'
        ems_file = root_dir / 'EMS.txt'

        if logistics_file.exists():
            content = logistics_file.read_text(encoding='utf-8')
            doc, _ = KnowledgeDocument.objects.update_or_create(
                title='CAL Logistics Blueprint & Functional Spec',
                defaults={'source_type': 'txt', 'raw_text': content, 'status': 'published'}
            )
            # Chunks
            for i in range(0, len(content), 700):
                KnowledgeChunk.objects.get_or_create(
                    document=doc,
                    chunk_index=i // 700,
                    defaults={'chunk_text': content[i:i+700], 'metadata': {'source': 'callogisitic.txt'}}
                )
            self.stdout.write(self.style.SUCCESS("[OK] Ingested callogisitic.txt into RAG knowledge chunks"))

        if ems_file.exists():
            content = ems_file.read_text(encoding='utf-8')
            doc, _ = KnowledgeDocument.objects.update_or_create(
                title='CALems Enterprise Master Blueprint & Encyclopedia',
                defaults={'source_type': 'txt', 'raw_text': content, 'status': 'published'}
            )
            for i in range(0, len(content), 800):
                KnowledgeChunk.objects.get_or_create(
                    document=doc,
                    chunk_index=i // 800,
                    defaults={'chunk_text': content[i:i+800], 'metadata': {'source': 'EMS.txt'}}
                )
            self.stdout.write(self.style.SUCCESS("[OK] Ingested EMS.txt into RAG knowledge chunks"))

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
        self.stdout.write(self.style.SUCCESS("CALDIM IntelliSolve AI database successfully initialized!"))
