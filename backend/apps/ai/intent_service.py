import re
import logging
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)

class IntentType:
    GENERAL_KNOWLEDGE = 'general_knowledge'
    BUSINESS_CONSULTATION = 'business_consultation'
    CALDIM_PRODUCT_INQUIRY = 'caldim_product_inquiry'
    PRODUCT_COMPARISON = 'product_comparison'
    PRODUCT_RECOMMENDATION = 'product_recommendation'

class IntentClassifier:
    """
    Intelligent intent classification service for CALDIM IntelliSolve AI.
    Reassesses intent dynamically on every message, distinguishes general queries from
    business consulting, explicit product inquiries, comparisons, and recommendation requests.
    Prevents aggressive product promotion and enforces strict knowledge routing boundaries.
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
        'which tool should i use', 'what do you recommend for my company'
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

    BUSINESS_PROBLEM_TRIGGERS = [
        'problem', 'issue', 'inefficient', 'delay', 'tracking issue', 'tracking problem',
        'bottleneck', 'struggling with', 'facing issue', 'high cost', 'downtime',
        'how can i improve', 'how to optimize', 'improve efficiency', 'how can we automate',
        'reduce error', 'discrepancy', 'loss of pay', 'manual work', 'accuracy'
    ]

    def classify(self, message: str, conversation_history: List[Any] = None) -> Dict[str, Any]:
        """
        Classifies visitor query into one of the 5 canonical intents.
        Resolves conversational context references (e.g. 'our product', 'that module', 'explain it further').
        """
        text = message.strip()
        text_lower = text.lower()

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

        # 1. PRODUCT COMPARISON INTENT
        # Matches if query explicitly asks to compare CALDIM product with an external system
        is_comparison = any(trigger in text_lower for trigger in self.COMPARISON_TRIGGERS)
        is_caldim_involved = any(p in text_lower for p in self.CALDIM_PRODUCT_NAMES) or implicit_caldim_ref
        
        if is_comparison and is_caldim_involved:
            return {
                'intent': IntentType.PRODUCT_COMPARISON,
                'confidence': 0.95,
                'reason': 'Explicit product comparison between CALDIM and external solution',
                'target_product': context_product or 'CAL Logistics',
                'requires_caldim_knowledge': True,
                'requires_external_research': True,
                'allow_product_promotion': False
            }

        # 2. PRODUCT RECOMMENDATION INTENT
        # Matches when visitor asks for advice on which CALDIM product fits their requirements
        is_recommendation = any(trigger in text_lower for trigger in self.RECOMMENDATION_TRIGGERS)
        if is_recommendation:
            return {
                'intent': IntentType.PRODUCT_RECOMMENDATION,
                'confidence': 0.94,
                'reason': 'Visitor requesting specific CALDIM product recommendation for requirements',
                'target_product': None,
                'requires_caldim_knowledge': True,
                'requires_external_research': False,
                'allow_product_promotion': True
            }

        # 3. EXPLICIT CALDIM PRODUCT INQUIRY INTENT
        # Matches direct queries about CALDIM portfolio, CAL Logistics, CALems, standalone viability, etc.
        is_direct_caldim = any(p in text_lower for p in self.CALDIM_PRODUCT_NAMES)
        is_module_query = any(k in text_lower for k in ['module', 'feature', 'capability', 'standalone', 'offer', 'portfolio', 'architecture'])
        
        if is_direct_caldim or implicit_caldim_ref:
            # Check if it's general or product-specific
            if any(k in text_lower for k in ['what products does caldim offer', 'what does caldim offer', 'caldim portfolio', 'what products do you offer']):
                return {
                    'intent': IntentType.CALDIM_PRODUCT_INQUIRY,
                    'confidence': 0.98,
                    'reason': 'Inquiry regarding overall CALDIM product suite',
                    'target_product': 'all',
                    'requires_caldim_knowledge': True,
                    'requires_external_research': False,
                    'allow_product_promotion': True
                }

            target = context_product or 'cal logistics'
            for prod in self.CALDIM_PRODUCT_NAMES:
                if prod in text_lower:
                    target = prod
                    break

            return {
                'intent': IntentType.CALDIM_PRODUCT_INQUIRY,
                'confidence': 0.96,
                'reason': f'Explicit product inquiry regarding {target}',
                'target_product': target,
                'requires_caldim_knowledge': True,
                'requires_external_research': False,
                'allow_product_promotion': True
            }

        # 4. GENERAL KNOWLEDGE INTENT
        # Matches definitions, technology concepts (e.g. 'What is n8n?', 'What is ERP?')
        is_general_pattern = False
        matched_concept = None
        for pattern in self.GENERAL_KNOWLEDGE_PATTERNS:
            match = re.match(pattern, text_lower)
            if match:
                concept = match.group(1).strip()
                # Ensure it's not a CALDIM product query disguised as 'what is'
                if not any(p in concept for p in self.CALDIM_PRODUCT_NAMES):
                    is_general_pattern = True
                    matched_concept = concept
                    break

        is_standalone_tech = any(
            text_lower == tech or text_lower.startswith(f"what is {tech}") or text_lower.startswith(f"explain {tech}")
            for tech in self.GENERAL_TECH_TOPICS
        )

        if (is_general_pattern or is_standalone_tech) and not is_caldim_involved:
            return {
                'intent': IntentType.GENERAL_KNOWLEDGE,
                'confidence': 0.95,
                'reason': f'General technological concept inquiry: {matched_concept or text}',
                'target_product': None,
                'requires_caldim_knowledge': False,
                'requires_external_research': False,
                'allow_product_promotion': False
            }

        # 5. BUSINESS PROBLEM / CONSULTATION INTENT
        # Matches operational bottlenecks, friction, inefficiencies, or optimization inquiries
        is_business_problem = any(trigger in text_lower for trigger in self.BUSINESS_PROBLEM_TRIGGERS)
        if is_business_problem or any(k in text_lower for k in ['warehouse', 'inventory', 'payroll', 'attendance', 'machine', 'factory', 'plant', 'maintenance']):
            return {
                'intent': IntentType.BUSINESS_CONSULTATION,
                'confidence': 0.92,
                'reason': 'Operational business challenge or consultative discovery',
                'target_product': None,
                'requires_caldim_knowledge': False, # Do not load CALDIM specs into consultative diagnosis
                'requires_external_research': False,
                'allow_product_promotion': False # Must provide independent solution first
            }

        # Default fallback: Treat as general knowledge or consultative inquiry based on phrasing
        return {
            'intent': IntentType.GENERAL_KNOWLEDGE if 'what' in text_lower or 'how' in text_lower else IntentType.BUSINESS_CONSULTATION,
            'confidence': 0.80,
            'reason': 'Default intent detection',
            'target_product': None,
            'requires_caldim_knowledge': False,
            'requires_external_research': False,
            'allow_product_promotion': False
        }

intent_classifier = IntentClassifier()
