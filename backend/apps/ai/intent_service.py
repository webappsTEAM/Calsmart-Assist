import re
import logging
from typing import Dict, Any, List, Tuple, Optional

logger = logging.getLogger(__name__)

class IntentType:
    GENERAL_KNOWLEDGE = 'general_knowledge'
    TECHNICAL_EXPLANATION = 'technical_explanation'
    BUSINESS_CONSULTATION = 'business_consultation'
    CALDIM_PRODUCT_INQUIRY = 'caldim_product_inquiry'
    PRODUCT_COMPARISON = 'product_comparison'
    PRODUCT_RECOMMENDATION = 'product_recommendation'


class DomainType:
    WORKFORCE = 'workforce'
    WAREHOUSE = 'warehouse'
    MAINTENANCE = 'maintenance'
    ENERGY = 'energy'
    INTEGRATION = 'integration'
    PHARMACY = 'pharmacy'
    RETAIL = 'retail'
    MANUFACTURING = 'manufacturing'
    LOGISTICS = 'logistics'
    HOSPITALITY = 'hospitality'
    SERVICES = 'services'
    GENERAL = 'general'


class IntentClassifier:
    """
    Intelligent intent classification service for CALDIM IntelliSolve AI.
    Understands the complete semantic meaning of every user message:
    - Business domain (Workforce/HRMS, Warehouse/WMS, Maintenance/CMMS, Energy/EMS, Integration, General)
    - User's actual problem and requested solution
    - Functional & technical requirements
    - Explicit product inquiries (strictly separated from business problem consultations)
    - External market research & inspiration requests
    - Visualization relevance
    """

    CALDIM_PRODUCT_NAMES = [
        'cal logistics', 'callogistics', 'cal-logistics',
        'calems', 'cal ems', 'cal-ems',
        'caltims', 'cal tims', 'cal-tims',
        'caltrack', 'cal track', 'cal-track',
        'calbuy', 'cal buy', 'cal-buy',
        'texora', 'texora ai', 'texora-ai',
        'caldim product', 'caldim offer', 'caldim solution', 'caldim portfolio'
    ]

    COMPARISON_TRIGGERS = [
        'compare', 'versus', ' vs ', ' vs.', 'difference between',
        'differ from', 'compared to', 'alternative to', 'how does cal logistics differ',
        'how does calems differ', 'better than'
    ]

    RECOMMENDATION_TRIGGERS = [
        'which caldim product', 'which product is suitable', 'which product should i',
        'recommend a caldim', 'recommend a product', 'which solution addresses',
        'suit my requirements', 'suits my requirements', 'best fit for my',
        'which tool should i use', 'what do you recommend for my company',
        'what caldim products can address', 'address this requirement',
        'can address this requirement', 'address my requirement', 'products can address'
    ]

    GENERAL_KNOWLEDGE_PATTERNS = [
        r'^\s*what is ([a-z0-9\s\-_]+)\??$',
        r'^\s*what are ([a-z0-9\s\-_]+)\??$',
        r'^\s*explain ([a-z0-9\s\-_]+)\??$',
        r'^\s*how does ([a-z0-9\s\-_]+) work\??$',
        r'^\s*what does ([a-z0-9\s\-_]+) mean\??$',
        r'^\s*define ([a-z0-9\s\-_]+)\??$'
    ]

    GENERAL_TECH_TOPICS = [
        'n8n', 'erp', 'wms', 'tms', 'rfid', 'iot', 'microservices', 'digital twin',
        'machine learning', 'artificial intelligence', 'api', 'rest api', 'scada',
        'plc', 'barcode', 'ble', 'agv', 'cloud', 'saas', 'on-premise', 'mes',
        'supply chain', 'predictive maintenance', 'blockchain', 'docker', 'kubernetes'
    ]

    # Domain keyword patterns with word-boundary checks (\b) to eliminate substring collisions
    DOMAIN_PATTERNS = {
        DomainType.WORKFORCE: [
            r'\btimesheet\b', r'\bpayroll\b', r'\battendance\b', r'\bshift\b', r'\bshifts\b',
            r'\bovertime\b', r'\bbiometric\b', r'\bclock\s*in\b', r'\bclock\s*out\b',
            r'\bwage\b', r'\bwages\b', r'\bpayslip\b', r'\bpayslips\b', r'\bhrms\b',
            r'\bworkforce\b', r'\bleave\s*management\b', r'\bprovident\s*fund\b',
            r'\bpf\b', r'\besi\b', r'\btds\b', r'\bstatutory\s*compliance\b',
            r'\broster\b', r'\btime\s*tracking\b', r'\bmanpower\b', r'\bworker\b', r'\bemployee\b'
        ],
        DomainType.WAREHOUSE: [
            r'\bwarehouse\b', r'\binventory\b', r'\bstock\b', r'\bwms\b', r'\bputaway\b',
            r'\bpicking\b', r'\bbin\b', r'\bbins\b', r'\bracking\b', r'\bracks\b',
            r'\bsku\b', r'\bskus\b', r'\bpallet\b', r'\bpallets\b', r'\bdispatch\b',
            r'\bgrn\b', r'\bgoods\s*receipt\b', r'\bcycle\s*count\b', r'\bmaterial\s*receiving\b',
            r'\blogistics\b', r'\bmanifest\b', r'\bdock\s*bay\b'
        ],
        DomainType.MAINTENANCE: [
            r'\bmachine\s*maintenance\b', r'\basset\b', r'\bassets\b', r'\bpreventive\s*maintenance\b',
            r'\b(?:machine|equipment|line|unplanned|plant|frequent)\s*breakdowns?\b', r'\bcmms\b', r'\bwork\s*order\b', r'\bwork\s*orders\b',
            r'\bmttr\b', r'\bmtbf\b', r'\bequipment\s*maintenance\b', r'\bspares\s*inventory\b',
            r'\bcaltrack\b', r'\bvibration\s*sensor\b', r'\buptime\b', r'\boee\b'
        ],
        DomainType.ENERGY: [
            r'\benergy\s*management\b', r'\bems\b', r'\bpower\s*consumption\b', r'\bkwh\b',
            r'\bpeak\s*demand\b', r'\bpower\s*factor\b', r'\bsubmeter\b', r'\bcalems\b',
            r'\bcarbon\s*footprint\b', r'\benergy\s*audit\b'
        ],
        DomainType.INTEGRATION: [
            r'\bn8n\b', r'\bwebhook\b', r'\bwebhooks\b', r'\bmiddleware\b', r'\bdata\s*pipeline\b',
            r'\bapi\s*integration\b', r'\bconnector\b', r'\bkafka\b', r'\brabbitmq\b'
        ],
        DomainType.PHARMACY: [
            r'\bmedical\s*(?:shop|store|store)?\b', r'\bpharmacy\b', r'\bpharmaceuticals?\b',
            r'\bchemist\b', r'\bmedicines?\b', r'\bdrug\s*store\b', r'\bprescription\b',
            r'\bschedule\s*[hx]\b', r'\bfefo\b', r'\bbatch\s*expiry\b', r'\bexpiry\s*date\b',
            r'\bclinic\b', r'\bdispensary\b', r'\bdrugs?\b', r'\bpharma\b', r'\bmedical\b'
        ],
        DomainType.RETAIL: [
            r'\bretail\s*(?:shop|store)?\b', r'\bsupermarket\b', r'\bgrocery\b',
            r'\bcounter\s*billing\b', r'\bpos\b', r'\bpoint\s*of\s*sale\b',
            r'\bbarcode\s*billing\b', r'\bboutique\b', r'\bmerchandise\b', r'\bdepartmental\s*store\b'
        ],
        DomainType.MANUFACTURING: [
            r'\bmanufacturing\b', r'\bfactory\b', r'\bshop\s*floor\b', r'\bproduction\s*line\b',
            r'\bassembly\s*line\b', r'\bplant\b', r'\bmachine\s*shop\b', r'\bfabrication\b',
            r'\bjob\s*work\b', r'\bbom\b', r'\bbill\s*of\s*materials\b',
            r'\btextile\s*mill\b', r'\bspinning\b', r'\bcasting\b', r'\bfoundry\b'
        ],
        DomainType.LOGISTICS: [
            r'\bfleet\b', r'\btrucking\b', r'\btransportation\b', r'\btms\b',
            r'\bgps\s*tracking\b', r'\bdriver\b', r'\broute\s*planning\b',
            r'\b3pl\b', r'\bfreight\b', r'\bvehicle\s*tracking\b', r'\bdispatch\s*planning\b'
        ],
        DomainType.HOSPITALITY: [
            r'\brestaurant\b', r'\bcafe\b', r'\bkitchen\b', r'\bfood\s*delivery\b',
            r'\bkot\b', r'\btable\s*order\b', r'\bbakery\b', r'\bbar\b', r'\bhotel\b'
        ],
        DomainType.SERVICES: [
            r'\bservice\s*business\b', r'\bconsulting\b', r'\bagency\b',
            r'\bit\s*services\b', r'\bprofessional\s*services\b', r'\bclient\s*billing\b',
            r'\bproject\s*tracking\b'
        ]
    }

    DOMAIN_LABELS = {
        DomainType.WORKFORCE: 'Workforce Management / HRMS',
        DomainType.WAREHOUSE: 'Warehouse Management / WMS',
        DomainType.MAINTENANCE: 'Asset & Machine Maintenance / CMMS',
        DomainType.ENERGY: 'Energy Management / EMS',
        DomainType.INTEGRATION: 'Systems Integration & Automation',
        DomainType.PHARMACY: 'Pharmacy & Medical Retail Management',
        DomainType.RETAIL: 'Retail Store & POS Management',
        DomainType.MANUFACTURING: 'Industrial & Discrete Manufacturing',
        DomainType.LOGISTICS: 'Fleet & Transportation Logistics',
        DomainType.HOSPITALITY: 'Hospitality & Restaurant Management',
        DomainType.SERVICES: 'Professional & Business Services',
        DomainType.GENERAL: 'General Business & Technology Advisory'
    }

    MARKET_BENCHMARKS = {
        DomainType.WORKFORCE: [
            'Darwinbox', 'greytHR', 'SAP SuccessFactors', 'Workday HCM', 'Oracle Fusion Cloud HCM'
        ],
        DomainType.WAREHOUSE: [
            'Manhattan Associates WMS', 'Blue Yonder WMS', 'SAP EWM', 'Infor WMS'
        ],
        DomainType.MAINTENANCE: [
            'IBM Maximo', 'SAP PM (Plant Maintenance)', 'Fiix by Rockwell Automation', 'MaintainX'
        ],
        DomainType.ENERGY: [
            'Schneider Electric EcoStruxure', 'Siemens Desigo CC', 'Yokogawa Energy Management'
        ],
        DomainType.INTEGRATION: [
            'n8n (Workflow Automation)', 'Apache Kafka', 'MuleSoft AnyPoint', 'Workato'
        ],
        DomainType.PHARMACY: [
            'Marg ERP 9+ (Pharma)', 'RedBook Pharmacy POS', 'SwilERP Pharmacy', 'Pharmarack'
        ],
        DomainType.RETAIL: [
            'Lightspeed Retail', 'Shopify POS', 'Square for Retail', 'Gofrugal POS'
        ],
        DomainType.MANUFACTURING: [
            'SAP S/4HANA Manufacturing', 'Plex MES by Rockwell Automation', 'Infor CloudSuite Industrial', 'Epicor'
        ],
        DomainType.LOGISTICS: [
            'Oracle OTM (Transportation Management)', 'Descartes TMS', 'FarEye Fleet Routing', 'Locus Dispatch'
        ]
    }

    def determine_domain(self, message: str, conversation_history: List[Any] = None) -> Tuple[str, str, int]:
        """
        Determines the business domain using word-boundary regex scoring.
        Prioritizes the current user message to allow clean, instant context switching.
        Returns: (domain_key, domain_label, score)
        """
        text = (message or '').lower()

        # Score current message first
        msg_scores = {d: 0 for d in self.DOMAIN_PATTERNS}
        for domain, patterns in self.DOMAIN_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, text):
                    msg_scores[domain] += 2  # Current message has 2x weight

        top_current_domain = max(msg_scores, key=msg_scores.get)
        if msg_scores[top_current_domain] > 0:
            return top_current_domain, self.DOMAIN_LABELS[top_current_domain], msg_scores[top_current_domain]

        # If current message is brief (e.g. "📐 Visualize Workflow", "Tell me more", "Yes please"):
        # Walk conversation history backwards to locate the most recent user requirement
        if conversation_history:
            for m in reversed(conversation_history):
                role = getattr(m, 'role', '')
                content = (getattr(m, 'content', '') or '').lower()
                # Skip action triggers and short confirmations
                if any(k in content for k in ['visualize', 'diagram', 'yes', 'show me', 'ok', 'sure']) and len(content.split()) <= 4:
                    continue

                hist_scores = {d: 0 for d in self.DOMAIN_PATTERNS}
                for domain, patterns in self.DOMAIN_PATTERNS.items():
                    for pat in patterns:
                        if re.search(pat, content):
                            hist_scores[domain] += 1

                top_hist_domain = max(hist_scores, key=hist_scores.get)
                if hist_scores[top_hist_domain] > 0:
                    return top_hist_domain, self.DOMAIN_LABELS[top_hist_domain], hist_scores[top_hist_domain]

        return DomainType.GENERAL, self.DOMAIN_LABELS[DomainType.GENERAL], 0

    def classify(self, message: str, conversation_history: List[Any] = None) -> Dict[str, Any]:
        """
        Classifies visitor query into one of the canonical intents, extracts full business domain,
        identifies user requirements, market research requests, and visualization relevance.
        """
        text = message.strip()
        text_lower = text.lower()

        # Determine domain and score
        domain_key, domain_label, domain_score = self.determine_domain(text, conversation_history)

        # Context resolution: inspect last 2 messages if pronouns or implicit references used
        context_product = None
        has_context_caldim = False
        if conversation_history:
            recent_texts = [
                m.content.lower() 
                for m in conversation_history[-3:] 
                if hasattr(m, 'content')
            ]
            combined_recent = " ".join(recent_texts)
            for prod in self.CALDIM_PRODUCT_NAMES:
                if prod in combined_recent:
                    context_product = prod
                    has_context_caldim = True
                    break

        implicit_caldim_ref = has_context_caldim and (
            any(ref in text_lower for ref in [
                'this product', 'that product', 'the product', 'our product',
                'this module', 'its module', 'all its module', 'the module',
                'can it operate', 'can it work', 'does it support', 'explain it further',
                'tell me more about it', 'what about standalone',
                'compare it', 'compare this', 'compare with'
            ]) or (
                any(trigger in text_lower for trigger in self.COMPARISON_TRIGGERS) and 
                any(p in text_lower for p in [' it', ' this', ' that'])
            )
        )

        is_direct_caldim = any(p in text_lower for p in self.CALDIM_PRODUCT_NAMES)
        is_caldim_involved = is_direct_caldim or implicit_caldim_ref

        # Specific user requirement flags
        requests_module_breakdown = any(re.search(p, text_lower) for p in [
            r'\bmodules?\b', r'\bmodule\s*breakdown\b', r'\bcomponents?\b', r'\bhierarchy\b',
            r'\bfeatures?\s*under\b', r'\bcapabilities\b'
        ])

        requests_market_research = any(re.search(p, text_lower) for p in [
            r'\binspiration\b', r'\binspirations\b', r'\bwhere\s*can\s*i\s*take\s*inspiration\b',
            r'\brobust\s*systems\s*on\s*the\s*market\b', r'\bmarket\b', r'\bcompetitors?\b',
            r'\balternatives?\b', r'\bstudy\s*for\s*inspiration\b', r'\bother\s*systems\b',
            r'\bmarket\s*research\b', r'\bbest\s*in\s*class\b', r'\bleading\s*systems\b'
        ])

        requests_visualization = any(re.search(p, text_lower) for p in [
            r'\bvisual\b', r'\bvisualize\b', r'\bworkflow\b', r'\barchitecture\b',
            r'\bdiagram\b', r'\bdraw\b', r'\bflowchart\b', r'\broadmap\b', r'\buse\s*case\b'
        ])

        # Problem / Solution extraction
        actual_problem = ""
        requested_solution = ""
        functional_requirements = []
        technical_requirements = []

        if domain_key == DomainType.WORKFORCE:
            actual_problem = "Capturing accurate employee hours across shifts, calculating overtime, and automating error-free payroll and compliance reconciliation"
            requested_solution = "Comprehensive Timesheet, Attendance & Payroll Management System (HRMS)"
            functional_requirements = [
                "Biometric & geofenced employee punch capture",
                "Automated shift scheduling, grace period, and overtime calculation",
                "Multi-tier supervisor approval workflow",
                "Gross-to-net payroll processing with statutory deductions (PF, ESI, TDS)",
                "One-click payslip distribution & direct bank transfer batch export"
            ]
            technical_requirements = [
                "Biometric terminal & mobile app edge integration",
                "Central ERP (SAP/Tally) bi-directional payroll sync",
                "Audit trail logging & role-based access control (RBAC)",
                "Offline edge punch buffer with automatic reconciliation"
            ]
        elif domain_key == DomainType.WAREHOUSE:
            actual_problem = "Untracked material movement, bin allocation opacity, inventory discrepancies, and picking bottlenecks"
            requested_solution = "Digital Warehouse Management System (WMS) with End-to-End Traceability"
            functional_requirements = [
                "Dock-bay goods receipt & automated PO verification",
                "Directed putaway & 3D dynamic bin slotting (ABC analysis)",
                "Wave & batch pick dispatch with shortest-path routing",
                "Real-time inventory ledger & stock balance tracking"
            ]
            technical_requirements = [
                "Handheld rugged barcode/RFID scanner integration",
                "Sub-second Central ERP (SAP/Tally) inventory sync",
                "Offline scanning buffer for dead-zone operations"
            ]
        elif domain_key == DomainType.MAINTENANCE:
            actual_problem = "Unplanned machine breakdowns, lack of preventive schedules, and unorganized maintenance spare parts"
            requested_solution = "Asset Health & Predictive Maintenance Management System (CMMS)"
            functional_requirements = [
                "Digital asset registry & hierarchy mapping",
                "Condition-based & scheduled preventive maintenance work orders",
                "Technician dispatch with mobile checklist verification",
                "MTTR, MTBF, and equipment uptime analytics"
            ]
            technical_requirements = [
                "IoT edge sensor telemetry (vibration/temperature)",
                "PLC/SCADA industrial protocol integration (Modbus/OPC-UA)"
            ]
        elif domain_key == DomainType.PHARMACY:
            actual_problem = "Managing pharmaceutical inventory by batch numbers, tracking strict expiry dates (FEFO), fast counter POS billing, and Schedule H/X regulatory compliance"
            requested_solution = "Comprehensive Pharmacy & Medical Retail Management System (PMS) with Batch-Expiry Control & Regulatory Compliance"
            functional_requirements = [
                "Real-time inventory with unique batch number and expiry date tracking (FEFO picking)",
                "High-speed POS counter billing with barcode scanning and generic medicine substitution lookup",
                "Automated statutory compliance registers (Schedule H, H1, and X drug logging with doctor & patient records)",
                "Near-expiry automated alerts (30/60/90 days) and Return-to-Vendor (RTV) credit tracking",
                "Automated distributor purchase orders based on minimum safety stock reorder thresholds",
                "Patient profile and prescription record archiving with refill reminders"
            ]
            technical_requirements = [
                "1D/2D Barcode scanner and thermal receipt printer hardware integration",
                "Electronic cash drawer and barcode label printer integration",
                "Accounting bridge (Tally Prime / QuickBooks) for automated tax and ledger sync",
                "Local offline billing buffer to ensure zero downtime during internet outages"
            ]
        elif domain_key == DomainType.RETAIL:
            actual_problem = "Multi-SKU inventory visibility, counter billing bottlenecks, barcode scanning speed, and customer loyalty retention"
            requested_solution = "Retail Point-of-Sale (POS) & Store Inventory Management System"
            functional_requirements = [
                "Fast barcode counter billing with multi-tender payment support (Cash, UPI, Card)",
                "Real-time multi-SKU stock ledger and low-stock replenishment alerts",
                "Customer relationship management (CRM) with loyalty points and digital invoices",
                "Supplier purchase management with purchase order (PO) generation and GRN reconciliation"
            ]
            technical_requirements = [
                "Barcode scanner, thermal printer, and cash drawer hardware integration",
                "Payment gateway and dynamic UPI QR code generator",
                "ERP/Accounting software synchronization"
            ]
        elif domain_key == DomainType.MANUFACTURING:
            actual_problem = "Shop-floor production tracking bottlenecks, material scrap rate, unmonitored machine downtime, and manual BOM management"
            requested_solution = "Manufacturing Execution System (MES) & Shop Floor Automation"
            functional_requirements = [
                "Multi-level Bill of Materials (BOM) and job-work order management",
                "Shop-floor stage tracking from raw material inward to finished goods dispatch",
                "Real-time Overall Equipment Effectiveness (OEE) and machine downtime monitoring",
                "In-line Quality Control (QC) inspection and defect quarantine"
            ]
            technical_requirements = [
                "PLC/SCADA industrial protocol telemetry (Modbus/OPC-UA)",
                "Barcode/RFID station tracking on assembly line",
                "Bi-directional ERP production order sync"
            ]
        elif domain_key == DomainType.LOGISTICS:
            actual_problem = "Unoptimized delivery routes, opaque fleet vehicle location, delayed dispatch, and high transit fuel costs"
            requested_solution = "Transportation Management System (TMS) & Fleet Intelligence Platform"
            functional_requirements = [
                "Real-time GPS vehicle tracking and driver trip assignment",
                "Dynamic route optimization and multi-drop dispatch planning",
                "Electronic Proof of Delivery (e-POD) with signature and photo capture",
                "Fleet maintenance, fuel telemetry, and driver performance scorecard"
            ]
            technical_requirements = [
                "IoT GPS tracking telematics & OBD-II vehicle integration",
                "Driver mobile app with offline-capable route navigation",
                "ERP sales order and billing synchronization"
            ]
        elif domain_key == DomainType.HOSPITALITY:
            actual_problem = "Table order lag, Kitchen Order Ticket (KOT) bottlenecks, recipe inventory tracking, and dynamic delivery aggregator sync"
            requested_solution = "Restaurant POS & Hospitality Kitchen Management System"
            functional_requirements = [
                "Visual table management, captain ordering app, and digital KOT routing",
                "Ingredient-level recipe stock deduction upon billing",
                "Online delivery aggregator menu & order sync (Zomato/Swiggy)",
                "Daily sales register, cash drawer reconciliation, and food cost analytics"
            ]
            technical_requirements = [
                "Kitchen display system (KDS) and thermal kitchen ticket printers",
                "Handheld ordering terminals and UPI QR payment integration"
            ]
        elif domain_key == DomainType.SERVICES:
            actual_problem = "Client billable hours leakage, project milestone tracking, contractor invoices, and unbilled expense recovery"
            requested_solution = "Professional Services Automation (PSA) & Client Project Billing Hub"
            functional_requirements = [
                "Project milestone & task timesheet tracking",
                "Automated retainer and milestone billing generation",
                "Expense logging with receipt capture and client chargeback",
                "Resource utilization and project profitability reporting"
            ]
            technical_requirements = [
                "Project management tools integration (Jira/Asana)",
                "Client payment portal and accounting sync"
            ]

        # 1. PRODUCT COMPARISON INTENT
        # Matches if query explicitly asks to compare CALDIM product with an external system
        is_comparison = any(trigger in text_lower for trigger in self.COMPARISON_TRIGGERS)
        if is_comparison and is_caldim_involved:
            return {
                'intent': IntentType.PRODUCT_COMPARISON,
                'confidence': 0.95,
                'domain': domain_key,
                'domain_label': domain_label,
                'actual_problem': actual_problem,
                'requested_solution': requested_solution,
                'functional_requirements': functional_requirements,
                'technical_requirements': technical_requirements,
                'requests_module_breakdown': requests_module_breakdown,
                'requests_market_research': requests_market_research or True,
                'requests_visualization': requests_visualization,
                'target_product': context_product or 'CAL Logistics',
                'is_caldim_product_inquiry': True,
                'allow_product_promotion': False,
                'requires_caldim_knowledge': True,
                'requires_external_research': True,
                'market_references': self.MARKET_BENCHMARKS.get(domain_key, [])
            }

        # 2. PRODUCT RECOMMENDATION INTENT
        # Matches when visitor explicitly asks for recommendation on CALDIM products
        is_recommendation = any(trigger in text_lower for trigger in self.RECOMMENDATION_TRIGGERS)
        if is_recommendation:
            return {
                'intent': IntentType.PRODUCT_RECOMMENDATION,
                'confidence': 0.94,
                'domain': domain_key,
                'domain_label': domain_label,
                'actual_problem': actual_problem,
                'requested_solution': requested_solution,
                'functional_requirements': functional_requirements,
                'technical_requirements': technical_requirements,
                'requests_module_breakdown': requests_module_breakdown,
                'requests_market_research': requests_market_research,
                'requests_visualization': requests_visualization,
                'target_product': None,
                'is_caldim_product_inquiry': True,
                'allow_product_promotion': True,
                'requires_caldim_knowledge': True,
                'requires_external_research': False,
                'market_references': self.MARKET_BENCHMARKS.get(domain_key, [])
            }

        # 3. EXPLICIT CALDIM PRODUCT INQUIRY INTENT
        # Matches direct queries about CALDIM portfolio, CAL Logistics, CALems, CALTIMS, etc.
        if is_caldim_involved:
            target = context_product or 'all'
            for prod in self.CALDIM_PRODUCT_NAMES:
                if prod in text_lower:
                    target = prod
                    break

            return {
                'intent': IntentType.CALDIM_PRODUCT_INQUIRY,
                'confidence': 0.96,
                'domain': domain_key,
                'domain_label': domain_label,
                'actual_problem': actual_problem,
                'requested_solution': requested_solution,
                'functional_requirements': functional_requirements,
                'technical_requirements': technical_requirements,
                'requests_module_breakdown': requests_module_breakdown,
                'requests_market_research': requests_market_research,
                'requests_visualization': requests_visualization,
                'target_product': target,
                'is_caldim_product_inquiry': True,
                'allow_product_promotion': True,
                'requires_caldim_knowledge': True,
                'requires_external_research': False,
                'market_references': self.MARKET_BENCHMARKS.get(domain_key, [])
            }

        # 4. TECHNICAL EXPLANATION INTENT
        # Matches inquiries into how systems/protocols/architectures function (e.g. "How does a digital twin work?")
        is_tech_explanation = any(text_lower.startswith(prefix) for prefix in [
            'how does ', 'how do ', 'explain how ', 'how can microservices', 'how to connect plc',
            'how does rfid communicate', 'how does kafka handle', 'explain the architecture of',
            'technical explanation', 'how does an erp sync'
        ]) or any(k in text_lower for k in [
            'how does it work', 'how does a digital twin work', 'how does rfid work', 'how do webhooks work',
            'how does scada connect', 'how does plc communication work'
        ])

        if is_tech_explanation:
            return {
                'intent': IntentType.TECHNICAL_EXPLANATION,
                'confidence': 0.96,
                'domain': domain_key,
                'domain_label': domain_label,
                'actual_problem': "Technical concept and architectural understanding",
                'requested_solution': f"Technical explanation for {text}",
                'functional_requirements': [],
                'technical_requirements': [],
                'requests_module_breakdown': False,
                'requests_market_research': False,
                'requests_visualization': requests_visualization,
                'target_product': None,
                'is_caldim_product_inquiry': False,
                'allow_product_promotion': False,
                'requires_caldim_knowledge': False,
                'requires_external_research': False,
                'market_references': []
            }

        # 5. GENERAL KNOWLEDGE INTENT (e.g. "What is n8n?", "What is ERP?")
        is_general_pattern = False
        matched_concept = None
        for pattern in self.GENERAL_KNOWLEDGE_PATTERNS:
            match = re.match(pattern, text_lower)
            if match:
                concept = match.group(1).strip()
                if not any(p in concept for p in self.CALDIM_PRODUCT_NAMES):
                    is_general_pattern = True
                    matched_concept = concept
                    break

        is_standalone_tech = any(
            text_lower == tech or text_lower.startswith(f"what is {tech}") or text_lower.startswith(f"explain {tech}")
            for tech in self.GENERAL_TECH_TOPICS
        )

        if is_general_pattern or is_standalone_tech:
            return {
                'intent': IntentType.GENERAL_KNOWLEDGE,
                'confidence': 0.95,
                'domain': DomainType.GENERAL,
                'domain_label': self.DOMAIN_LABELS[DomainType.GENERAL],
                'actual_problem': "General technological concept inquiry",
                'requested_solution': f"Objective explanation of {matched_concept or text}",
                'functional_requirements': [],
                'technical_requirements': [],
                'requests_module_breakdown': False,
                'requests_market_research': False,
                'requests_visualization': False,
                'target_product': None,
                'is_caldim_product_inquiry': False,
                'allow_product_promotion': False,
                'requires_caldim_knowledge': False,
                'requires_external_research': False,
                'market_references': []
            }

        # 6. BUSINESS PROBLEM / CONSULTATION INTENT
        # Matches operational bottlenecks, business solution requests (e.g. timesheet + payroll system)
        return {
            'intent': IntentType.BUSINESS_CONSULTATION,
            'confidence': 0.93,
            'domain': domain_key,
            'domain_label': domain_label,
            'actual_problem': actual_problem or "Operational efficiency and system automation",
            'requested_solution': requested_solution or f"Independent business solution for {domain_label}",
            'functional_requirements': functional_requirements,
            'technical_requirements': technical_requirements,
            'requests_module_breakdown': requests_module_breakdown,
            'requests_market_research': requests_market_research,
            'requests_visualization': requests_visualization or True,
            'is_detailed_solution_request': (
                (requests_module_breakdown and requests_market_research) or
                any(w in text_lower for w in [
                    'i need', 'we need', 'complete module', 'module breakdown',
                    'tell me all the modules', 'full system', 'modules and where',
                    'i want software', 'we want software', 'want software', 'need software',
                    'software for my', 'system for my', 'software for a', 'system for a',
                    'solution for my', 'how can i automate', 'how to automate',
                    'how do i automate', 'recommend software', 'suggest software',
                    'what software', 'build a system', 'develop a software'
                ])
            ),
            'target_product': None,
            'is_caldim_product_inquiry': False,
            'allow_product_promotion': False,  # Strict: independent solution first, no aggressive promotion
            'requires_caldim_knowledge': False,
            'requires_external_research': requests_market_research,
            'market_references': self.MARKET_BENCHMARKS.get(domain_key, []) if requests_market_research else []
        }

intent_classifier = IntentClassifier()
