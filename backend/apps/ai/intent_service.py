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


class OrchestrationIntent:
    NEW_REQUIREMENT = 'NEW_REQUIREMENT'
    FOLLOW_UP = 'FOLLOW_UP'
    NEW_DOMAIN = 'NEW_DOMAIN'
    TOPIC_COMBINATION = 'TOPIC_COMBINATION'
    EXPLICIT_DETAILED_EXPLANATION = 'EXPLICIT_DETAILED_EXPLANATION'
    VISUALIZATION_REQUEST = 'VISUALIZATION_REQUEST'
    CALDIM_PRODUCT_INQUIRY = 'CALDIM_PRODUCT_INQUIRY'
    GENERAL_KNOWLEDGE = 'GENERAL_KNOWLEDGE'
    EXTERNAL_RESEARCH_REQUEST = 'EXTERNAL_RESEARCH_REQUEST'


class QuestionComplexity:
    SIMPLE = 'simple_question'                    # Feasibility, yes/no, quick check (60-150 words)
    FUNCTIONAL = 'functional_question'            # Operational workflow, process, rules (150-350 words)
    TECHNICAL = 'technical_implementation'        # Code, API, schema, technical depth
    PRODUCT_DISCOVERY = 'product_discovery'        # Product recommendation, capabilities, fit
    COMPREHENSIVE = 'comprehensive_analysis'      # End-to-end audit, full architecture, gap matrix, roadmap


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
    BEAUTY = 'beauty'
    COMMERCE = 'commerce'
    RECRUITMENT = 'recruitment'
    GENERAL = 'general'


class IntentClassifier:
    """
    Intelligent intent classification service for CAL SmartAssist.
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
        'calbuy', 'cal buy', 'cal-buy',
        'calcart', 'cal cart', 'cal-cart',
        'calrims', 'cal rims', 'cal-rims',
        'calsteel', 'cal steel', 'cal-steel',
        'calmisc', 'cal misc', 'cal-misc',
        'calprojects', 'cal projects', 'cal-projects',
        'interior management', 'interior-management', 'voomet',
        'cal asset management', 'asset management', 'cal asset', 'calasset', 'asset-management', 'cal-asset-management',
        'tvs ped', 'tvs-ped', 'tvsped', 'tvs-ped-portal', 'ped portal', 'ped material handling', 'cal-ped', 'cal ped',
        'caldim product', 'caldim offer', 'caldim solution', 'caldim portfolio'
    ]

    COMPARISON_TRIGGERS = [
        'compare', 'versus', ' vs ', ' vs.', 'difference between',
        'differ from', 'compared to', 'alternative to', 'how does cal logistics differ',
        'how does calems differ', 'better than'
    ]

    RECOMMENDATION_TRIGGERS = [
        'which caldim product', 'which product is suitable', 'which product should i',
        'which product supports', 'which caldim software', 'what caldim product',
        'what caldim products', 'caldim product fit', 'hrms product fit', 'product fit',
        'supports this requirement', 'support this requirement', 'supports my requirement',
        'recommend a caldim', 'recommend a product', 'suggest a product',
        'which solution addresses', 'suit my requirements', 'suits my requirements',
        'best fit for my', 'which tool should i use', 'what do you recommend for my company',
        'what caldim products can address', 'address this requirement',
        'can address this requirement', 'address my requirement', 'products can address',
        'caldim ecosystem', 'does caldim have a product'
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
            r'\bvibration\s*sensor\b', r'\buptime\b', r'\boee\b'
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
            r'\btextile\s*mill\b', r'\bspinning\b', r'\bcasting\b', r'\bfoundry\b',
            r'\bmaterial\s*handling\b', r'\bped\b', r'\bplant\s*engineering\b', r'\btvs\b',
            r'\bconveyor\b', r'\btrolley\b', r'\bchecker\s*review\b', r'\bsop\s*checklist\b'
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
        ],
        DomainType.BEAUTY: [
            r'\bbeauty\b', r'\bskincare\b', r'\bsalon\b', r'\bspa\b', r'\bface\s*mesh\b',
            r'\bmakeover\b', r'\bvirtual\s*try-?on\b', r'\bdermatology\b', r'\bcosmetics\b',
            r'\bcomedogenic\b', r'\bno-show\b', r'\besthetician\b', r'\bfacial\s*analysis\b'
        ],
        DomainType.COMMERCE: [
            r'\bcalcart\b', r'\be-?commerce\b', r'\bstorefront\b', r'\bshopping\s*cart\b',
            r'\bcheckout\b', r'\bgift\s*card\b', r'\bstore\s*credit\b', r'\breverse\s*logistics\b',
            r'\bgst\s*invoic(?:e|ing)\b', r'\brazorpay\b', r'\bd2c\b', r'\bvariant\s*merchandising\b'
        ],
        DomainType.RECRUITMENT: [
            r'\bcalrims\b', r'\brecruitment\b', r'\bhiring\b', r'\bresume\s*screen(?:ing)?\b',
            r'\bapplicant\b', r'\bjob\s*posting\b', r'\bai\s*interview\b', r'\bproctoring\b',
            r'\boffer\s*letter\b', r'\bcandidate\b', r'\btalent\s*acquisition\b'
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
        DomainType.BEAUTY: 'Computer Vision Beauty Diagnostics & Salon Commerce',
        DomainType.COMMERCE: 'Digital Commerce, Modular Retail & GST Billing',
        DomainType.RECRUITMENT: 'Talent Acquisition & AI Hiring Automation',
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
        ],
        DomainType.BEAUTY: [
            'ModiFace (L\'Oréal)', 'Perfect Corp (YouCam)', 'Zenoti Salon Software', 'Fresha'
        ],
        DomainType.COMMERCE: [
            'Shopify Plus', 'Magento Commerce / Adobe Commerce', 'WooCommerce', 'BigCommerce'
        ],
        DomainType.RECRUITMENT: [
            'Greenhouse ATS', 'Lever', 'HireVue AI Interviews', 'HackerRank'
        ]
    }

    def score_message_domains(self, message: str) -> Dict[str, int]:
        """Scores every business domain present in the text using word-boundary regexes."""
        text = (message or '').lower()
        scores = {d: 0 for d in self.DOMAIN_PATTERNS}
        for domain, patterns in self.DOMAIN_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, text):
                    scores[domain] += 2
        return scores

    def determine_domain(self, message: str, conversation_history: List[Any] = None) -> Tuple[str, str, int]:
        """
        Determines the business domain using word-boundary regex scoring.
        Prioritizes the current user message to allow clean, instant context switching.
        Returns: (domain_key, domain_label, score)
        """
        text = (message or '').lower()
        msg_scores = self.score_message_domains(text)

        top_current_domain = max(msg_scores, key=msg_scores.get)
        if msg_scores[top_current_domain] > 0:
            return top_current_domain, self.DOMAIN_LABELS[top_current_domain], msg_scores[top_current_domain]

        # If current message is brief (e.g. "📐 Visualize Workflow", "Tell me more", "Yes please"):
        # Walk conversation history backwards to locate the most recent user requirement
        if conversation_history:
            for m in reversed(conversation_history):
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

    def classify_question_complexity(
        self,
        text: str,
        recent_messages: List[Any] = None,
        intent: str = None,
        orchestration_intent: str = None,
    ) -> str:
        """
        Classifies user intent complexity to drive adaptive conversational intelligence:
        - simple_question: Feasibility, yes/no, quick check (60-150 words).
        - functional_question: Operational workflow, follow-up process/rules (150-400 words).
        - technical_implementation: Code, API design, architecture, schemas.
        - product_discovery: Software selection, product recommendations, CALDIM capabilities.
        - comprehensive_analysis: Detailed Solution Mode for NEW_REQUIREMENT / NEW_DOMAIN /
          EXPLICIT_DETAILED_EXPLANATION / TOPIC_COMBINATION.
        """
        text_lower = (text or '').lower().strip()
        words = text_lower.split()
        word_count = len(words)

        # 0. Product discovery always routes to PRODUCT_DISCOVERY
        product_discovery_triggers = [
            'which caldim product', 'which product', 'recommend software', 'what software',
            'suggest software', 'recommend a solution', 'what caldim solution', 'which solution is best',
            'do you have software for', 'software for my', 'system for my', 'tool for my',
            'recommend a product', 'what products does caldim', 'which software supports',
            'what caldim software', 'supports this requirement', 'product fit'
        ]
        if intent in [IntentType.PRODUCT_RECOMMENDATION, IntentType.CALDIM_PRODUCT_INQUIRY, IntentType.PRODUCT_COMPARISON]:
            return QuestionComplexity.PRODUCT_DISCOVERY
        if any(t in text_lower for t in product_discovery_triggers):
            return QuestionComplexity.PRODUCT_DISCOVERY

        # 1. Orchestration-driven Comprehensive / Detailed Solution Mode
        if orchestration_intent in (
            OrchestrationIntent.NEW_REQUIREMENT,
            OrchestrationIntent.NEW_DOMAIN,
            OrchestrationIntent.EXPLICIT_DETAILED_EXPLANATION,
            OrchestrationIntent.TOPIC_COMBINATION,
        ):
            return QuestionComplexity.COMPREHENSIVE

        # Explicit comprehensive keywords
        comprehensive_triggers = [
            'analyze my entire', 'design a complete', 'design an end-to-end', 'end to end system',
            'full system architecture', 'comprehensive analysis', 'complete module breakdown',
            'gap analysis', 'gap assessment', 'full business analysis', 'entire operation',
            'complete inventory system', 'compare caldim solutions and identify missing',
            'implementation plan and roadmap', 'full implementation plan', 'detailed consulting report',
            'audit our entire', 'full blueprint', 'end-to-end architecture', 'end-to-end inventory',
            'step by step', 'step-by-step', 'complete payroll process', 'complete workflow',
            'end to end process', 'end-to-end process'
        ]
        if any(t in text_lower for t in comprehensive_triggers):
            return QuestionComplexity.COMPREHENSIVE

        # 2. Technical Implementation Triggers
        tech_impl_triggers = [
            'into react', 'in react', 'in python', 'in django', 'in javascript', 'in node',
            'in typescript', 'design an api', 'write code', 'code snippet', 'sample code',
            'code example', 'payload structure', 'database schema', 'table schema', 'entity relationship',
            'websocket', 'rest api', 'api endpoint', 'curl command', 'sdk integration',
            'how to implement', 'database model', 'schema design', 'sql query', 'sync with payroll at the database'
        ]
        if any(t in text_lower for t in tech_impl_triggers):
            return QuestionComplexity.TECHNICAL
        if intent == IntentType.TECHNICAL_EXPLANATION and any(w in text_lower for w in ['code', 'api', 'schema', 'payload', 'implement']):
            return QuestionComplexity.TECHNICAL

        # 3. Functional Follow-up Question (Workflow, Process, Business Rules, Integration Mechanism)
        functional_prefixes = [
            'how does ', 'how do ', 'how can i ', 'how should ', 'what is the process ',
            'how to connect ', 'how to link ', 'how we handle ', 'explain how ', 'explain '
        ]
        if any(text_lower.startswith(p) for p in functional_prefixes) or any(w in text_lower for w in ['workflow', 'process', 'business rules', 'calculation', 'approval', 'biometric', 'replenishment', 'compliance', 'tracking']):
            return QuestionComplexity.FUNCTIONAL

        # 4. Simple Question (Feasibility, Existence, Quick Yes/No Check)
        simple_prefixes = [
            'can i ', 'can we ', 'can employees ', 'can a user ', 'can the system ',
            'does this ', 'does it ', 'does caldim ', 'does the software ', 'do you support ',
            'do we have ', 'is it possible ', 'is there an ', 'is there a ', 'is there any ',
            'will it ', 'will this ', 'is gst supported', 'is barcode supported',
            'can you integrate', 'can a barcode scanner'
        ]
        is_simple_start = any(text_lower.startswith(p) for p in simple_prefixes)
        simple_feasibility_terms = [
            'support gst', 'support barcode', 'support rfid', 'integrate barcode', 'integrate a barcode',
            'mark attendance on mobile', 'work offline', 'export to excel', 'export to pdf'
        ]
        has_feasibility_term = any(t in text_lower for t in simple_feasibility_terms)

        if (is_simple_start or (has_feasibility_term and word_count <= 20)) and word_count <= 25:
            if not any(w in text_lower for w in ['how does', 'how do', 'explain workflow', 'step by step', 'design', 'architecture', 'integrated', 'integrate with']):
                return QuestionComplexity.SIMPLE

        if is_simple_start:
            return QuestionComplexity.SIMPLE

        return QuestionComplexity.FUNCTIONAL

    def classify(
        self,
        message: str,
        conversation_history: List[Any] = None,
        previous_context: Optional[Dict[str, Any]] = None,
        originating_message: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Classifies visitor query into canonical topic intent, orchestration intent
        (NEW_REQUIREMENT / FOLLOW_UP / NEW_DOMAIN / TOPIC_COMBINATION /
        EXPLICIT_DETAILED_EXPLANATION / VISUALIZATION_REQUEST / CALDIM_PRODUCT_INQUIRY /
        GENERAL_KNOWLEDGE / EXTERNAL_RESEARCH_REQUEST), business domain(s),
        and adaptive question complexity.
        """
        res = self._classify_core(
            message,
            conversation_history,
            previous_context=previous_context,
            originating_message=originating_message,
        )
        res['question_complexity'] = self.classify_question_complexity(
            message,
            conversation_history,
            res.get('intent'),
            res.get('orchestration_intent'),
        )
        return res

    def _determine_orchestration_intent(
        self,
        text_lower: str,
        base_intent: str,
        msg_scores: Dict[str, int],
        domain_key: str,
        requests_market_research: bool,
        requests_explicit_visual: bool,
        conversation_history: List[Any] = None,
        previous_context: Optional[Dict[str, Any]] = None,
        originating_message: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Determines the adaptive response orchestration strategy and multi-domain signals."""
        previous_context = previous_context or {}
        prev_domain = (previous_context.get('business_domain') or '').strip().lower()
        established_domains = list(previous_context.get('established_domains') or [])
        if prev_domain and prev_domain != DomainType.GENERAL and prev_domain not in established_domains:
            established_domains.append(prev_domain)

        # Look for all domains explicitly mentioned in the current message
        active_msg_domains = [d for d, sc in msg_scores.items() if sc > 0 and d != DomainType.GENERAL]
        # Treat logistics & warehouse or retail & commerce overlap carefully so single-domain phrases don't false-trigger combination
        distinct_domains = []
        for d in active_msg_domains:
            if d == DomainType.LOGISTICS and DomainType.WAREHOUSE in active_msg_domains and not any(k in text_lower for k in ['fleet', 'truck', 'route', 'vehicle', 'driver', 'tms']):
                continue
            distinct_domains.append(d)

        combination_triggers = [
            'integrate', 'integrated', 'integration between', 'combine', 'combined',
            'connect ', 'connected', 'link ', 'linked', 'together', 'unified', 'bridge',
            'sync ', 'work together', 'both '
        ]
        has_combination_verb = any(t in text_lower for t in combination_triggers)

        # Prior assistant context exists if we have prior non-greeting assistant messages or a proposed solution/problem
        prior_assistant_exists = bool(
            previous_context.get('proposed_solution')
            or previous_context.get('primary_problem')
            or (
                conversation_history
                and any(
                    getattr(m, 'role', '') == 'assistant'
                    and not (getattr(m, 'metadata', {}) or {}).get('is_initial_greeting')
                    for m in conversation_history
                )
            )
        )

        # Prior domain fallback from conversation history if previous_context wasn't populated yet
        if not prev_domain and conversation_history:
            for m in reversed(conversation_history):
                if getattr(m, 'role', '') == 'user':
                    h_scores = self.score_message_domains(getattr(m, 'content', '') or '')
                    top_h = max(h_scores, key=h_scores.get)
                    if h_scores[top_h] > 0:
                        prev_domain = top_h
                        if prev_domain not in established_domains:
                            established_domains.append(prev_domain)
                        break

        # 1. Explicit Visualization
        if requests_explicit_visual:
            return {
                'orchestration_intent': OrchestrationIntent.VISUALIZATION_REQUEST,
                'secondary_domains': [],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }

        # 2. CALDIM Product Inquiry / Recommendation / Comparison
        if base_intent in (
            IntentType.CALDIM_PRODUCT_INQUIRY,
            IntentType.PRODUCT_RECOMMENDATION,
            IntentType.PRODUCT_COMPARISON,
        ):
            return {
                'orchestration_intent': OrchestrationIntent.CALDIM_PRODUCT_INQUIRY,
                'secondary_domains': [],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }

        # 3. External Research Request
        if requests_market_research and not any(p in text_lower for p in ['i need', 'we need', 'i also need']):
            return {
                'orchestration_intent': OrchestrationIntent.EXTERNAL_RESEARCH_REQUEST,
                'secondary_domains': [],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }

        # 4. General Knowledge / Objective Tech Explanation
        if base_intent in (IntentType.GENERAL_KNOWLEDGE, IntentType.TECHNICAL_EXPLANATION):
            return {
                'orchestration_intent': OrchestrationIntent.GENERAL_KNOWLEDGE,
                'secondary_domains': [],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }

        # 5. Topic Combination: 2+ domains in query with integration verb, OR current domain combines with an established domain
        if has_combination_verb and len(distinct_domains) >= 2:
            return {
                'orchestration_intent': OrchestrationIntent.TOPIC_COMBINATION,
                'secondary_domains': [d for d in distinct_domains if d != domain_key],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }
        if has_combination_verb and prev_domain and domain_key != DomainType.GENERAL and domain_key != prev_domain and len(established_domains) >= 1:
            if any(k in text_lower for k in ['previous', 'both', 'with payroll', 'with inventory', 'with attendance', 'with warehouse', 'can they', 'be integrated']):
                return {
                    'orchestration_intent': OrchestrationIntent.TOPIC_COMBINATION,
                    'secondary_domains': [d for d in established_domains if d != domain_key],
                    'domain_switched': False,
                    'previous_domain': prev_domain,
                }

        # 6. Explicit Detailed Explanation
        explicit_detail_triggers = [
            'step by step', 'step-by-step', 'complete payroll process', 'complete process',
            'complete workflow', 'end-to-end', 'end to end', 'full workflow',
            'full system architecture', 'comprehensive analysis', 'complete module breakdown',
            'explain in detail', 'walk me through the entire', 'explain the entire'
        ]
        if any(t in text_lower for t in explicit_detail_triggers):
            return {
                'orchestration_intent': OrchestrationIntent.EXPLICIT_DETAILED_EXPLANATION,
                'secondary_domains': [],
                'domain_switched': bool(prev_domain and domain_key != DomainType.GENERAL and domain_key != prev_domain),
                'previous_domain': prev_domain,
            }

        # Requirement introduction signals
        new_requirement_triggers = [
            'i need', 'we need', 'i also need', 'we also need', 'also need',
            'i want a', 'we want a', 'i want software', 'we want software',
            'looking for a', 'looking to build', 'want to build', 'build a ',
            'design a ', 'need a ', 'need software', 'solution for my', 'system for my',
            'solution for our', 'system for our', 'i have a ', 'we have a ', 'i have ',
            'we operate', 'we run', 'how to manage ', 'how can i manage ', 'how do i manage ',
            'how can i automate', 'how to automate', 'manage my ', 'automate my '
        ]
        is_explicit_new_req = any(t in text_lower for t in new_requirement_triggers)

        # Follow-up question signals (focused aspect of current system or clicked suggestion)
        follow_up_prefixes = [
            'how does ', 'how do ', 'what about ', 'can it ', 'does it ', 'can this ',
            'does this ', 'explain ', 'what happens when', 'how are ', 'how is ',
            'what if ', 'tell me more about', 'show me ', 'can you explain '
        ]
        is_follow_up_phrase = (
            bool(originating_message)
            or any(text_lower.startswith(p) for p in follow_up_prefixes)
            or bool(re.search(r'\bphase\s*[1-4]\b', text_lower))
            or any(k in text_lower for k in ['overtime', 'statutory', 'biometric', 'replenishment', 'batch and serial', 'bin location', 'approval workflow', 'cycle count'])
        )

        # 7. New Domain Switch (distinct business domain introduced after an earlier active domain)
        has_msg_domain = any(sc > 0 for sc in msg_scores.values())
        if prev_domain and prev_domain != DomainType.GENERAL and has_msg_domain and domain_key != prev_domain:
            # Explicit new domain introduction (e.g. "I also need warehouse inventory management")
            if is_explicit_new_req or not is_follow_up_phrase:
                return {
                    'orchestration_intent': OrchestrationIntent.NEW_DOMAIN,
                    'secondary_domains': [],
                    'domain_switched': True,
                    'previous_domain': prev_domain,
                }

        # 8. New Business Requirement (first major requirement or explicit new requirement phrasing)
        if is_explicit_new_req or (not prior_assistant_exists and has_msg_domain and not is_follow_up_phrase):
            return {
                'orchestration_intent': OrchestrationIntent.NEW_REQUIREMENT,
                'secondary_domains': [d for d in distinct_domains if d != domain_key] if len(distinct_domains) > 1 else [],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }

        # 9. Follow-up on existing topic/domain
        if prior_assistant_exists or is_follow_up_phrase:
            return {
                'orchestration_intent': OrchestrationIntent.FOLLOW_UP,
                'secondary_domains': [],
                'domain_switched': False,
                'previous_domain': prev_domain,
            }

        return {
            'orchestration_intent': OrchestrationIntent.NEW_REQUIREMENT if has_msg_domain else OrchestrationIntent.GENERAL_KNOWLEDGE,
            'secondary_domains': [],
            'domain_switched': False,
            'previous_domain': prev_domain,
        }

    def _classify_core(
        self,
        message: str,
        conversation_history: List[Any] = None,
        previous_context: Optional[Dict[str, Any]] = None,
        originating_message: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Internal core classification logic.
        """
        text = message.strip()
        text_lower = text.lower()

        # Score current message explicitly AND determine domain cleanly
        msg_scores = self.score_message_domains(text_lower)
        domain_key, domain_label, domain_score = self.determine_domain(text, conversation_history)

        # If suggestion clicked on an originating message and current suggestion didn't name a domain, inherit originating message's domain
        if domain_score == 0 and originating_message is not None:
            orig_meta = getattr(originating_message, 'metadata', {}) or {}
            orig_ctx = orig_meta.get('context_state') or {}
            orig_dom = (orig_ctx.get('business_domain') or '').strip().lower()
            if orig_dom and orig_dom in self.DOMAIN_LABELS:
                domain_key = orig_dom
                domain_label = self.DOMAIN_LABELS[orig_dom]
            else:
                # Try scoring originating message content directly
                orig_scores = self.score_message_domains(getattr(originating_message, 'content', '') or '')
                top_orig = max(orig_scores, key=orig_scores.get)
                if orig_scores[top_orig] > 0:
                    domain_key = top_orig
                    domain_label = self.DOMAIN_LABELS[top_orig]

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
            r'\brobust\s*systems\s*on\s*the\s*market\b', r'\bcompetitors?\b',
            r'\balternatives?\b', r'\bstudy\s*for\s*inspiration\b', r'\bother\s*systems\b',
            r'\bmarket\s*research\b', r'\bbest\s*in\s*class\b', r'\bleading\s*systems\b'
        ])

        requests_visualization = any(re.search(p, text_lower) for p in [
            r'\bvisual\b', r'\bvisualize\b', r'\bdiagram\b', r'\bdraw\b', r'\bflowchart\b',
            r'\bshow\s+(?:me\s+)?(?:the\s+)?(?:system\s+)?architecture\b',
            r'\bview\s+(?:the\s+)?(?:system\s+)?architecture\b',
            r'\bshow\s+(?:me\s+)?(?:the\s+)?roadmap\b', r'\bview\s+implementation\s+roadmap\b',
            r'\ber\s*diagram\b', r'\berd\b'
        ])

        has_msg_domain_hit = any(sc > 0 for sc in msg_scores.values())
        prior_context_exists = bool(
            (previous_context or {}).get('proposed_solution')
            or (previous_context or {}).get('business_domain')
            or originating_message is not None
        )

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
        elif domain_key == DomainType.BEAUTY:
            actual_problem = "Subjective skin diagnostics, high salon appointment no-shows, fragmented client consultation records, and unmonitored ingredient allergens"
            requested_solution = "AI Computer Vision Skincare Diagnostic & B2B Salon Marketplace Platform"
            functional_requirements = [
                "468-point 3D facial landmark mesh skin diagnostics across 8 clinical metrics",
                "Real-time AR virtual makeover try-on for lipstick, blush, and foundation",
                "OCR ingredient scanner with comedogenic and chemical conflict alerts",
                "Two-sided salon booking engine with atomic 10-minute hold slot locking",
                "Predictive ML no-show risk scoring with automated reminder workflows"
            ]
            technical_requirements = [
                "MediaPipe client-side / edge computer vision model acceleration",
                "Model Memory Guard falling back to classical CV under memory constraints (< 1GB RAM)",
                "FastAPI async background worker pipeline and secure time-limited signed image URLs",
                "Razorpay payment gateway & WhatsApp/SMS notification gateway"
            ]
        elif domain_key == DomainType.COMMERCE:
            actual_problem = "Overselling during high-concurrency flash sales, error-prone GST invoicing, reconciliation discrepancies, and high return rates"
            requested_solution = "Multi-Tenant Modular E-Commerce Engine & Statutory GST Billing Hub"
            functional_requirements = [
                "Multi-tenant store engine with custom domain DNS challenge verification",
                "Concurrency-safe inventory allocation using database advisory locks",
                "Automated Indian statutory GST calculation with HSN resolution and legal sequential invoices",
                "Razorpay cryptographic payment verification and idempotent webhook processing",
                "Structured reverse logistics, return authorization FSM, and customer store credit ledgers"
            ]
            technical_requirements = [
                "PostgreSQL row-level locking (SELECT FOR UPDATE) and connection pooling",
                "Double-entry append-only stored-value ledgers",
                "Asynchronous worker daemon for background payment and cart recovery"
            ]
        elif domain_key == DomainType.RECRUITMENT:
            actual_problem = "Manual resume screening bottlenecks, interview scheduling delays, candidate proctoring and impersonation fraud, and unstructured evaluation feedback"
            requested_solution = "AI-Powered Talent Acquisition & Proctored Interview Operating System"
            functional_requirements = [
                "AI resume parsing with multi-dimensional skill and experience scoring",
                "Live conversational AI interview room with aptitude, technical, and behavioral stages",
                "Multi-modal proctoring with face detection, audio anomalies, and tab-switch alerts",
                "Sandboxed multi-language coding execution engine (Python, Java, C++, Node.js)",
                "Automated offer letter templating and employee onboarding with digital ID cards"
            ]
            technical_requirements = [
                "Docker/subprocess isolated code sandbox execution",
                "WebSocket streaming for real-time live interview proctoring telemetry",
                "Headless Puppeteer PDF generation for cryptographic ID cards and offer letters"
            ]

        def _finalize(result: Dict[str, Any]) -> Dict[str, Any]:
            orch = self._determine_orchestration_intent(
                text_lower=text_lower,
                base_intent=result.get('intent', IntentType.BUSINESS_CONSULTATION),
                msg_scores=msg_scores,
                domain_key=result.get('domain', DomainType.GENERAL),
                requests_market_research=bool(result.get('requests_market_research')),
                requests_explicit_visual=requests_visualization,
                conversation_history=conversation_history,
                previous_context=previous_context,
                originating_message=originating_message,
            )
            result.update(orch)
            return result

        # 1. PRODUCT COMPARISON INTENT
        # Matches if query explicitly asks to compare CALDIM product with an external system
        is_comparison = any(trigger in text_lower for trigger in self.COMPARISON_TRIGGERS)
        if is_comparison and is_caldim_involved:
            return _finalize({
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
            })

        # 2. PRODUCT RECOMMENDATION INTENT
        # Matches when visitor explicitly asks for recommendation on CALDIM products
        is_recommendation = any(trigger in text_lower for trigger in self.RECOMMENDATION_TRIGGERS)
        if is_recommendation:
            return _finalize({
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
            })

        # 3. EXPLICIT CALDIM PRODUCT INQUIRY INTENT
        # Matches direct queries about CALDIM portfolio, CAL Logistics, CALems, CALTIMS, etc.
        if is_caldim_involved:
            target = context_product or 'all'
            for prod in self.CALDIM_PRODUCT_NAMES:
                if prod in text_lower:
                    target = prod
                    break

            return _finalize({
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
            })

        # 4. TECHNICAL EXPLANATION INTENT (abstract tech/protocols ONLY — NOT domain operational follow-ups)
        is_abstract_tech_topic = any(t in text_lower for t in [
            'digital twin', 'rfid', 'kafka', 'webhook', 'webhooks', 'scada', 'plc',
            'microservices', 'rest api', 'erp sync', 'cloud architecture', 'mqtt', 'opc-ua'
        ])
        is_tech_explanation = (
            is_abstract_tech_topic
            and any(text_lower.startswith(prefix) for prefix in [
                'how does ', 'how do ', 'explain how ', 'how can microservices', 'how to connect plc',
                'how does rfid communicate', 'how does kafka handle', 'explain the architecture of',
                'technical explanation', 'how does an erp sync'
            ])
        ) or any(k in text_lower for k in [
            'how does a digital twin work', 'how does rfid work', 'how do webhooks work',
            'how does scada connect', 'how does plc communication work'
        ])

        if is_tech_explanation and not (prior_context_exists and has_msg_domain_hit and domain_key != DomainType.INTEGRATION):
            return _finalize({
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
            })

        # 5. GENERAL KNOWLEDGE INTENT (e.g. "What is n8n?", "What is ERP?" — NOT operational domain follow-ups!)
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

        # Critical guard: "How does overtime calculation work?" has has_msg_domain_hit=True (workforce),
        # so NEVER misclassify business-domain operational questions as GENERAL_KNOWLEDGE!
        if (is_standalone_tech or (is_general_pattern and not has_msg_domain_hit and not prior_context_exists)):
            return _finalize({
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
            })

        # 6. BUSINESS PROBLEM / CONSULTATION INTENT
        # Matches operational bottlenecks, business solution requests (e.g. timesheet + payroll system)
        return _finalize({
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
            'requests_visualization': requests_visualization,
            'is_detailed_solution_request': (
                (requests_module_breakdown and requests_market_research) or
                any(w in text_lower for w in [
                    'i need', 'we need', 'also need', 'complete module', 'module breakdown',
                    'tell me all the modules', 'full system', 'modules and where',
                    'i want software', 'we want software', 'want software', 'need software',
                    'software for my', 'system for my', 'software for a', 'system for a',
                    'solution for my', 'how can i automate', 'how to automate',
                    'how do i automate', 'recommend software', 'suggest software',
                    'what software', 'build a system', 'develop a software',
                    'i have ', 'we have ', 'how to manage ', 'step by step', 'step-by-step'
                ])
            ),
            'target_product': None,
            'is_caldim_product_inquiry': False,
            'allow_product_promotion': False,
            'requires_caldim_knowledge': False,
            'requires_external_research': requests_market_research,
            'market_references': self.MARKET_BENCHMARKS.get(domain_key, []) if requests_market_research else []
        })

intent_classifier = IntentClassifier()
