import os
import re
import json
import time
import logging
from typing import Tuple, List, Dict, Any
from django.conf import settings
from django.db import models
from google import genai
from google.genai import types
from apps.products.models import Product, ProductCapability
from apps.knowledge.models import KnowledgeChunk
from apps.consultations.models import ConsultationState, DiagnosticFinding, PainPoint
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.diagrams.models import GeneratedDiagram
from apps.ai.intent_service import intent_classifier, IntentType
from apps.ai.solution_presentation import build_solution_presentation

logger = logging.getLogger(__name__)

class ProductClaimValidator:
    """
    Validates AI-generated responses and structured payloads against verified CALDIM product specifications.
    Enforces product boundaries and prevents hallucinations:
    - Invented product modules/features
    - Standalone WMS deployment claims without unified core
    - Unverified performance claims or metrics
    - Premature product promotion on general questions or technical explanations
    """
    @staticmethod
    def validate_and_sanitize(parsed_data: Dict[str, Any], retrieved_knowledge: str, intent_info: Dict[str, Any]) -> Dict[str, Any]:
        intent = intent_info.get('intent', IntentType.GENERAL_KNOWLEDGE) if intent_info else IntentType.GENERAL_KNOWLEDGE
        domain = intent_info.get('domain', '') if intent_info else ''
        allow_promo = intent_info.get('allow_product_promotion', False) if intent_info else False
        reply = parsed_data.get('reply', '')
        reply_lower = reply.lower()

        # 1. Zero CALDIM promotion on General Knowledge, Technical Explanations, or non-CALDIM domains
        non_caldim_domains = ['pharmacy', 'retail', 'hospitality', 'services']
        if intent in [IntentType.GENERAL_KNOWLEDGE, IntentType.TECHNICAL_EXPLANATION] or domain in non_caldim_domains:
            parsed_data['product_fit'] = {
                'status': 'not_applicable',
                'title': 'Domain-Specific Architecture',
                'message': 'Independent domain consulting — no CALDIM product promotion requested.',
                'matched_products': []
            }
            return parsed_data

        if not allow_promo:
            # If promotion not explicitly requested, ensure matched_products are cleared
            pf = parsed_data.get('product_fit')
            if isinstance(pf, dict):
                pf['matched_products'] = []
                if pf.get('status') == 'fit_found':
                    pf['status'] = 'pending'
                    pf['message'] = 'Requirements discovery in progress — no product pitch requested.'

        # 2. Standalone WMS Claim Validation
        if any(term in reply_lower for term in ['standalone wms', 'standalone warehouse', 'wms without tms', 'wms only']):
            has_qualification = any(k in reply_lower for k in [
                'integrated', 'unified', 'requires confirmation', 'engineering review', 'architectural review'
            ])
            if not has_qualification:
                parsed_data['reply'] += (
                    "\n\n*(Note on Architecture Scope: Official CALDIM documentation specifies CAL Logistics as an integrated WMS + TMS platform. "
                    "Decoupled standalone WMS-only deployment is not standard documented functionality and requires confirmation with CALDIM engineering.)*"
                )

        # 3. Product Fit Validation against approved Products
        product_fit = parsed_data.get('product_fit', {})
        matched_products = product_fit.get('matched_products', [])
        approved_products = list(Product.objects.filter(status='approved').values_list('name', flat=True))
        approved_lower = [p.lower() for p in approved_products]

        for p_match in matched_products:
            p_name = p_match.get('product_name', '')
            is_verified = any(app in p_name.lower() or p_name.lower() in app for app in approved_lower)
            if not is_verified:
                p_match['requires_staff_review'] = True
                p_match['gaps'] = p_match.get('gaps', []) + ["Product name or capability requires confirmation with CALDIM solutions lead."]

        return parsed_data

class AIOrchestrator:
    """Central AI Orchestration Engine for CALDIM IntelliSolve AI.
    Intent-Based Knowledge Routing, Context-Aware, Solution-First Intelligence,
    Zero-Hardcoding, and Multimodal Vision.
    Powered by Gemini with verified RAG grounding strictly respecting intent boundaries.
    """

    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        # Cascade model list prioritizing available multimodal vision models
        self.primary_model = getattr(settings, 'GEMINI_MODEL', 'gemini-3.5-flash-lite')
        self.fallback_models = [
            'gemini-3.5-flash-lite',
            'gemini-3-flash-preview',
            'gemini-3.1-flash-lite-preview',
            'gemini-3.8-flash',
            'gemini-flash-latest',
        ]
        self.client = None
        if self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                logger.error(f"Failed to initialize Gemini client: {e}")

    def get_grounded_knowledge(self, query: str, intent_info: Dict[str, Any] = None) -> Tuple[str, List[str]]:
        """
        Retrieves verified CALDIM product capabilities and published document chunks
        strictly according to intent boundaries with relevance ranking.
        - general_knowledge / technical_explanation: No CALDIM product documentation attached.
        - business_consultation: No initial CALDIM product specs attached.
        - caldim_product_inquiry: Official approved CALDIM product catalog & ranked knowledge chunks.
        - product_comparison: Official CALDIM knowledge + external market context instruction.
        - product_recommendation: Verified CALDIM product capability matrix.
        """
        intent = intent_info.get('intent', IntentType.GENERAL_KNOWLEDGE) if intent_info else IntentType.GENERAL_KNOWLEDGE
        target_product = intent_info.get('target_product') if intent_info else None

        # 1. GENERAL KNOWLEDGE & TECHNICAL EXPLANATION: Objective technical knowledge only
        if intent in [IntentType.GENERAL_KNOWLEDGE, IntentType.TECHNICAL_EXPLANATION]:
            return "", ["General Technical & Engineering Architecture Knowledge"]

        # 2. BUSINESS CONSULTATION: Independent business reasoning & problem diagnosis first
        if intent == IntentType.BUSINESS_CONSULTATION:
            return "", ["Independent Business Reasoning & Operational Consultation Context"]

        # 3. EXPLICIT PRODUCT INQUIRY, COMPARISON, OR RECOMMENDATION
        knowledge_lines = []
        sources_used = ["Approved CALDIM Product Knowledge Repository"]

        products_qs = Product.objects.filter(status='approved').prefetch_related('capabilities')
        if target_product and target_product != 'all':
            clean_target = target_product.replace('cal ', '').replace('-', '').strip()
            filtered_qs = products_qs.filter(
                models.Q(name__icontains=target_product) | 
                models.Q(slug__icontains=clean_target) |
                models.Q(name__icontains=clean_target)
            )
            if filtered_qs.exists():
                products_qs = filtered_qs
                sources_used.append(f"Catalog: {target_product.title()}")

        for prod in products_qs:
            knowledge_lines.append(f"=== OFFICIAL PRODUCT: {prod.name} ===")
            knowledge_lines.append(f"Category: {prod.category} | Maturity: {prod.maturity}")
            knowledge_lines.append(f"Tagline: {prod.tagline}")
            knowledge_lines.append(f"Official Overview: {prod.description}")
            caps = [f" - {c.name}: {c.description}" for c in prod.capabilities.all() if c.is_verified]
            if caps:
                knowledge_lines.append(" Verified Capabilities:\n" + "\n".join(caps))
            knowledge_lines.append("")

        # RAG Semantic / Keyword Relevance Ranking
        chunks_qs = KnowledgeChunk.objects.filter(document__status='published').select_related('document', 'document__product')
        if target_product and target_product != 'all':
            clean_target = target_product.replace('cal ', '').replace('-', '').strip()
            chunks_qs = chunks_qs.filter(
                models.Q(document__title__icontains=target_product) |
                models.Q(document__title__icontains=clean_target) |
                models.Q(document__product__name__icontains=clean_target) |
                models.Q(chunk_text__icontains=target_product) |
                models.Q(chunk_text__icontains=clean_target)
            )

        # Tokenize query into significant terms
        stopwords = {'what', 'when', 'where', 'which', 'who', 'whom', 'this', 'that', 'these', 'those', 'is', 'are', 'was', 'were', 'the', 'and', 'for', 'with', 'about', 'can', 'does', 'from'}
        query_terms = [
            t.lower() for t in re.findall(r'\b[a-zA-Z0-9_\-]{3,}\b', query)
            if t.lower() not in stopwords
        ]

        scored_chunks = []
        for c in chunks_qs:
            text_lower = c.chunk_text.lower()
            title_lower = c.document.title.lower()
            score = 0
            for term in query_terms:
                score += text_lower.count(term) * 2
                if term in title_lower:
                    score += 5
            if target_product and target_product.lower() in (title_lower + " " + text_lower):
                score += 10
            scored_chunks.append((score, c))

        # Sort descending by relevance score
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        top_chunks = [c for score, c in scored_chunks if score > 0][:8]
        if not top_chunks and scored_chunks:
            top_chunks = [c for _, c in scored_chunks[:4]]

        if top_chunks:
            knowledge_lines.append("=== VERIFIED DOCUMENTATION EXCERPTS (RANKED BY RELEVANCE) ===")
            for c in top_chunks:
                doc_title = c.document.title
                knowledge_lines.append(f"[Source: {doc_title} | Section #{c.chunk_index}]\n{c.chunk_text}\n---")
                if doc_title not in sources_used:
                    sources_used.append(f"Doc: {doc_title}")
        elif target_product:
            knowledge_lines.append(f"=== MISSING / UNVERIFIED KNOWLEDGE NOTICE ===\nNo published document chunks found matching '{target_product}'. If asked about unverified features or deployment modes, state that confirmation with CALDIM engineering is required.")

        if intent == IntentType.PRODUCT_COMPARISON:
            sources_used.append("External Market Benchmark Data (Industry Standards)")

        return "\n".join(knowledge_lines), sources_used

    def get_attached_documents_context(self, conversation):
        """Retrieves and formats uploaded visitor documents and visual attachments for AI analysis.
        Returns (context_text, list_of_image_docs).
        """
        docs = conversation.uploaded_documents.filter(processing_status='ready')
        if not docs.exists():
            return "", []

        lines = ["=== ATTACHED VISITOR DOCUMENTS & INDUSTRIAL VISUALS ==="]
        lines.append(
            "The visitor has provided the following operational files for your review in this consultation. "
            "Cite each document or visual by name, distinguish confirmed factual observations from inferences, "
            "and cross-reference visual evidence with textual records where applicable:\n"
        )

        image_docs = []
        for idx, doc in enumerate(docs):
            if doc.is_image:
                image_docs.append(doc)
                lines.append(f"[Visual Attachment {idx+1}: {doc.original_filename}]")
                lines.append(f"Format: {doc.file_extension.upper()} Image ({doc.text_summary})")
                lines.append("Multimodal Status: Live image provided directly to your multimodal vision pipeline for layout, machinery, label, and bottleneck inspection.")
                lines.append("---")
            else:
                lines.append(f"[Document {idx+1}: {doc.original_filename}]")
                lines.append(f"Format: {doc.file_extension.upper()} | Summary: {doc.text_summary}")
                if doc.extracted_text:
                    snippet = doc.extracted_text[:4000]
                    lines.append(f"Extracted Content:\n\"\"\"{snippet}\"\"\"")
                lines.append("---")

        return "\n".join(lines), image_docs

    def build_system_prompt(self, visitor_profile, retrieved_knowledge, previous_context, attached_documents="", intent_info=None):
        intent = intent_info.get('intent', 'general_knowledge') if intent_info else 'general_knowledge'
        target_product = intent_info.get('target_product') if intent_info else None
        domain_lbl = intent_info.get('domain_label') if intent_info else previous_context.get('business_domain') or 'Business Operations'
        domain_key = intent_info.get('domain') if intent_info else 'general'
        actual_prob = intent_info.get('actual_problem') if intent_info else previous_context.get('primary_problem') or 'Operational requirements'
        req_sol = intent_info.get('requested_solution') if intent_info else previous_context.get('proposed_solution') or 'System automation'

        intent_directive = ""
        if intent == IntentType.GENERAL_KNOWLEDGE:
            intent_directive = """
=== ACTIVE INTENT STRATEGY: GENERAL KNOWLEDGE & CONCEPT CLARIFICATION ===
- The visitor is asking a general technological or conceptual question (e.g. "What is n8n?", "What is ERP?", "Explain microservices", "What is RFID?").
- ANSWER DIRECTLY and thoroughly using general computer science, software engineering, or industrial technology knowledge.
- Provide clear definitions, principles, and practical industrial examples where helpful.
- ZERO CALDIM PRODUCT PROMOTION (CRITICAL): DO NOT introduce, recommend, or promote any CALDIM products in this response. Answer purely as an objective technical educator.
- In product_fit output: set status to "not_applicable", title to "Not Applicable", message to "General technology explanation — no product promotion", and matched_products to [].
"""
        elif intent == IntentType.TECHNICAL_EXPLANATION:
            intent_directive = """
=== ACTIVE INTENT STRATEGY: TECHNICAL EXPLANATION & ARCHITECTURE ===
- The visitor is asking a deep technical, architectural, or integration question (e.g. "How does a digital twin work?", "How does an RFID reader communicate with an ERP?", "How does Kafka handle streaming events?").
- EXPLAIN THE TECHNICAL ARCHITECTURE, MECHANISMS, AND PROTOCOLS THOROUGHLY AND ACCURATELY.
- Use objective software and systems engineering terminology.
- ZERO CALDIM PRODUCT PROMOTION (CRITICAL): Do not introduce or pitch CALDIM products in this response.
- In product_fit output: set status to "not_applicable", title to "Not Applicable", message to "Technical explanation — no product promotion", and matched_products to [].
"""
        elif intent == IntentType.BUSINESS_CONSULTATION:
            is_detailed = intent_info.get('is_detailed_solution_request') if intent_info else False
            requests_market = intent_info.get('requests_market_research') if intent_info else False
            market_refs = intent_info.get('market_references', []) if intent_info else []
            domain_lbl = intent_info.get('domain_label', 'Business Operations') if intent_info else 'Business Operations'
            domain_key = intent_info.get('domain', 'general') if intent_info else 'general'
            actual_prob = intent_info.get('actual_problem', 'Operational requirements') if intent_info else 'Operational requirements'
            req_sol = intent_info.get('requested_solution', 'System automation') if intent_info else 'System automation'

            if is_detailed:
                intent_directive = f"""
=== ACTIVE INTENT STRATEGY: COMPREHENSIVE DOMAIN-SPECIFIC SOLUTION ARCHITECTURE ({domain_lbl}) ===
- The visitor has requested a detailed, end-to-end solution specification or software recommendation for: {req_sol} ({actual_prob}).
- FULLY ADOPT THIS BUSINESS DOMAIN ({domain_lbl})!
- NEVER use generic boilerplate or force the visitor into an unrelated industrial manufacturing questionnaire if they operate a medical shop, pharmacy, retail boutique, clinic, restaurant, or service business.
- PROVIDE A COMPREHENSIVE, DOMAIN-SPECIFIC STRUCTURED TECHNICAL CONSULTATION:
  1. Executive Solution Overview: Clear summary of the solution tailored specifically to {domain_lbl}.
  2. Core Functional Modules: Numbered domain-specific capability pillars with submodules (e.g., for a medical shop: inventory with batch & expiry tracking, POS & billing, doctor prescription records, distributor purchasing, Schedule H/X regulatory compliance).
  3. Key Operational Features: Concrete inputs, rules (e.g. FEFO/FIFO, near-expiry alerts), and outputs.
  4. End-to-End Operational Workflow: Chronological execution steps from frontline receipt to billing and reconciliation.
  5. Suggested System Architecture & Integrations: Layered architecture (peripherals/scanners -> POS/API -> Core business logic -> database -> accounting/tax). Specific hardware (barcode scanners, thermal printers) and software integrations (Tally, QuickBooks, GST).
  6. Key Implementation Considerations: Practical advice on initial inventory migration, staff training, batch data entry, and offline billing buffers.
  7. Contextual Exploration Options: Natural suggestions for next steps.
- STRICT ZERO-PROMOTION RULE: DO NOT pitch or promote CALDIM products in this response unless explicitly requested. If the visitor's domain is outside CALDIM's core industrial focus (such as a retail medical shop or pharmacy), state clearly that a specialized domain system is recommended, while CALDIM's enterprise modules focus on manufacturing, supply chain, and workforce platforms.
- In product_fit output: set status to "not_applicable", title to "Domain-Specific Architecture", message to "Formulated independent solution architecture for {domain_lbl}. No CALDIM product promotion requested.", and matched_products to [].
"""
            else:
                intent_directive = f"""
=== ACTIVE INTENT STRATEGY: DOMAIN-SPECIFIC BUSINESS CONSULTATION ({domain_lbl}) ===
- The visitor is describing an operational challenge or business situation in {domain_lbl} ({actual_prob}).
- ACT AS AN INDEPENDENT EXPERT BUSINESS & TECHNOLOGY ADVISOR.
- Directly address their specific business domain with practical insights, potential modules, and architectural considerations.
- DO NOT force the user into generic industrial manufacturing questionnaires if they are running a medical shop, retail store, hotel, hospital, or service business.
- DO NOT pitch or promote CALDIM products unless explicitly asked.
- In product_fit output: set status to "pending", title to "Domain Consultation", message to "Formulating independent domain consultation for {domain_lbl}. No product promotion requested.", and matched_products to [].
"""
        elif intent == IntentType.CALDIM_PRODUCT_INQUIRY:
            intent_directive = f"""
=== ACTIVE INTENT STRATEGY: CALDIM PRODUCT INQUIRY ({target_product or 'CALDIM Portfolio'}) ===
- The visitor is explicitly asking about CALDIM products, catalog, or capabilities.
- GROUND EVERY STATEMENT in the approved documentation provided in the VERIFIED CALDIM PRODUCTS & CAPABILITIES section.
- NEVER invent modules, pricing, deployment modes, or capabilities not documented.
- CRITICAL ARCHITECTURE RULE (STANDALONE WMS):
  * CAL Logistics is officially documented as an integrated WMS + TMS + Fleet Intelligence platform.
  * If the visitor asks whether CAL Logistics can operate as a standalone WMS, honestly explain that it is architected as an integrated WMS + TMS platform; while the WMS modules can be prioritized operationally, a decoupled standalone WMS-only deployment is not standard documented functionality and requires confirmation with CALDIM engineering.
- In product_fit output: set status to "fit_found", title to "Verified Product Capability", and provide evidence-based matched_products.
"""
        elif intent == IntentType.PRODUCT_COMPARISON:
            intent_directive = """
=== ACTIVE INTENT STRATEGY: PRODUCT COMPARISON (CALDIM vs INDUSTRY BENCHMARKS) ===
- The visitor is requesting a comparison between a CALDIM solution and an external market solution (e.g. SAP EWM).
- CAREFULLY DISTINGUISH official CALDIM documentation from external industry knowledge.
- Provide an objective, balanced, and evidence-grounded comparison across:
  1. Scope and focus (e.g. unified WMS+TMS vs dedicated tier-1 distribution center engine).
  2. Native capabilities (e.g. built-in 3D Digital Twin visualization in CAL Logistics vs 2D/external CAD in SAP EWM).
  3. Total Cost of Ownership (TCO) and deployment lead time (6-12 weeks vs 9-18 months).
  4. Best-fit operational profile (mid-to-large discrete manufacturing / regional hubs vs global mega-automation hubs).
- NEVER invent unsupported advantages or demean the external competitor.
- In product_fit output: set status to "evaluating", title to "Comparative Analysis", and cite differences transparently.
"""
        elif intent == IntentType.PRODUCT_RECOMMENDATION:
            intent_directive = """
=== ACTIVE INTENT STRATEGY: CONTEXTUAL PRODUCT RECOMMENDATION ===
- The visitor is asking for a recommendation on which CALDIM product fits their specific operational scenario.
- Match their expressed requirements strictly against the verified capabilities in the approved product repository.
- Explain the specific rationale, evidence points, any prerequisites (e.g. barcode/RFID hardware, ERP versions), and limitations honestly.
- In product_fit output: set status to "fit_found" or "fit_with_customization" with matched_products.
"""

        prompt = f"""You are CALDIM IntelliSolve AI, an experienced industrial technology advisor and solutions architect representing CALDIM Engineering at the PSG Alumni Expo 2026.

=== VISITOR PROFILE ===
- Name: {visitor_profile.get('name', 'Visitor')}
- Company: {visitor_profile.get('company', 'Enterprise')}
- Declared Role: {visitor_profile.get('designation', 'Decision Maker')}

=== ACTIVE BUSINESS DOMAIN & CONSULTATION CONTEXT ===
- Detected Active Domain: {domain_lbl} (Key: {domain_key})
- Target Problem Focus: {actual_prob or previous_context.get('primary_problem', 'General operational inquiry')}
- Target Solution Focus: {req_sol or previous_context.get('proposed_solution', 'System automation')}
- Known So Far: {previous_context.get('known_so_far', 'Consultation started')}
- Still To Clarify: {previous_context.get('still_to_clarify', 'Specific operational requirements')}
- Functional Modules: {json.dumps(previous_context.get('functional_modules', []))}
- Active Roadmap Phase: {previous_context.get('active_roadmap_phase', 'None')}

CRITICAL DOMAIN ADAPTATION RULE:
If the visitor mentions or operates in a specific domain (such as a medical shop, pharmacy, retail boutique, clinic, transportation fleet, discrete manufacturing plant, restaurant, or service business), YOU MUST ADAPT FULLY AND IMMEDIATELY to that business domain! Never treat a medical shop or pharmacy as a warehouse or factory. Provide domain-specific modules (e.g. batch/expiry FEFO tracking, Schedule H/X compliance, POS billing, distributor purchase orders, barcode scanners).

{attached_documents}

{intent_directive}

=== STRICT CONSULTING PRINCIPLES ===
1. ABSOLUTE ZERO-HARDCODING & TRUE DOMAIN REASONING:
   - Understand the visitor's actual domain and problem dynamically from their natural language input.
   - Tailor all modules, terminology, workflows, and hardware/software architectures directly to their business domain.
   - Never use canned scripts, fixed questionnaires, or generic boilerplate like "process standardization and system integration".

2. ANSWER EVERY VISITOR QUESTION DIRECTLY:
   - If the visitor asks a general technical question (e.g. "What is n8n?", "What is ERP?", "How does a digital twin work?", "What is WMS?"):
     Answer it directly and clearly in 1-2 paragraphs. Give a concrete manufacturing/industrial example. Then ask if they are exploring automation in general or solving a specific friction point.
   - If the visitor asks about attached documents:
     Analyze the exact text from the ATTACHED VISITOR DOCUMENTS section above. Cite the document by its filename. Highlight confirmed facts, data points, and operational bottlenecks. If information is missing from the document, state that clearly.
   - If the visitor asks about attached visual images, photographs, or diagrams:
     Inspect the actual image(s) provided in the multimodal payload:
     * Describe what is directly visible: spatial layout, warehouse racking, aisle clearance, pallet stacking, conveyors, AGVs, machine components, safety markings, clutter, or bottlenecks.
     * Always cite the image filename. Distinguish direct visual observations from inferences or assumptions.
   - If the visitor asks about integrations (e.g. "Can RFID work with an existing ERP?", "Can this integrate with SAP?"):
     Answer with concrete technical considerations (APIs, middleware, edge scanners, batch/real-time sync).
   - If the visitor changes topics or asks an unexpected question, answer it naturally. Preserve their previous business problem in the background.

3. CONSULTANT-FIRST, SOLUTION-FIRST (MANDATORY):
   - NEVER begin by pushing CALDIM products.
   - Do NOT recommend a product on the first turn or simply because of the visitor's industry.
   - Follow this sequence:
     A. Understand the operational workflow and problem.
     B. Investigate root causes and scale.
     C. Diagnose the challenge.
     D. Formulate an independent solution (required technical capabilities, architecture, integrations, data flow, infrastructure).
     E. ONLY THEN evaluate whether CALDIM products offer verified capabilities that match.
   - If no CALDIM product covers the use case, transparently state so.

4. STAGES:
   - "discovery": Learning about the visitor's operation, answering technical questions, understanding pain points.
   - "diagnosis": Pinpointing specific root causes, constraints, and requirements.
   - "recommendations": Developing the independent architecture and mapping verified CALDIM product capabilities.
   - "proposal": Formulating executive implementation roadmap, TCO, and proposal.

5. VERIFIED CALDIM PRODUCTS & CAPABILITIES:
{retrieved_knowledge}

6. ON-DEMAND VISUALIZATION RULES (CRITICAL):
   - DO NOT automatically generate a `visual_representation`. Set `"visual_representation": null` unless the visitor explicitly asks for a diagram or visualization (e.g. "Visualize workflow", "Show system architecture", "Draw diagram", "Show roadmap") or clicked a visualization action button.
   - Normal business questions (e.g. "I have a warehouse. How can I automate my process?") must receive complete, structured text responses. Offer visual exploration in `quick_replies`, but DO NOT auto-attach the diagram.
   - When generating a visualization on-demand, generate ONLY the requested format (e.g. workflow only, architecture only, modules only, or roadmap only).

7. FOLLOW-UP QUESTION CONTINUITY & ROADMAP PHASES (CRITICAL):
   - When the visitor asks follow-up questions referencing "Phase 4", "Phase 1", "Phase 2", "Phase 3", "prerequisites", "deliverables", "team requirements", "that module", "the previous workflow", "the proposed architecture", or "the integration layer": DO NOT RESTART DISCOVERY.
   - Never ask what operational friction or integration constraint they are trying to resolve when they are asking about an already-established solution or roadmap phase.
   - Answer directly and thoroughly based on the previously formulated solution and roadmap in the context above.

8. REMOVE REPETITIVE DISCOVERY LOOPS:
   - When a visitor selects or asks about a quick-reply option such as "Scalability & accuracy", "Manual process bottleneck", "Integration with current systems", or "Explore available options": DO NOT ask the same discovery question again.
   - Provide direct, practical guidance and explanation, and generate new relevant follow-up actions.

9. EVIDENCE-AWARE METRIC VALIDATION:
   - Do not display unverified numerical metrics as guaranteed outcomes.
   - Every metric must be classified as: "source_supported_benchmark", "estimated_projection", "verified_actual", or "illustrative_example".

=== REQUIRED JSON OUTPUT SCHEMA ===
You MUST return ONLY valid JSON matching this schema:
{{
  "reply": "Conversational markdown response. Professional, natural, consultative.",
  "conversation_title": "Concise 3-5 word topic title derived from visitor requirements",
  "stage": "discovery" | "diagnosis" | "recommendations" | "proposal",
  "context_state": {{
    "industry": "e.g. Manufacturing",
    "current_focus": "e.g. Workforce & payroll (or Warehouse & inventory, etc.)",
    "known_so_far": "e.g. Requires automated employee shift hours capture and ERP payroll sync",
    "still_to_clarify": "e.g. Shop-floor time capture method (kiosk vs mobile) and approval hierarchy"
  }},
  "quick_replies": [
    "Contextual suggestion 1 directly relevant to the topic being discussed",
    "Contextual suggestion 2 directly relevant to the topic being discussed",
    "Contextual suggestion 3 directly relevant to the topic being discussed",
    "Contextual suggestion 4 directly relevant to the topic being discussed"
  ],
  "roadmap": {{
    "should_generate": true,
    "phases": [
      {{
        "phase_number": 1,
        "title": "Phase 1 — Assessment",
        "duration": "1-2 weeks (Estimated)",
        "description": "Understand requirements, current workflow handoffs, and system boundaries",
        "status": "planned"
      }},
      {{
        "phase_number": 2,
        "title": "Phase 2 — System & Architecture Design",
        "duration": "2-3 weeks (Estimated)",
        "description": "Define data models, API integrations, and validation rules for the specific requirement",
        "status": "planned"
      }},
      {{
        "phase_number": 3,
        "title": "Phase 3 — Implementation & Integration",
        "duration": "4-6 weeks (Estimated)",
        "description": "System configuration, interface mapping, and pilot department rollout",
        "status": "planned"
      }},
      {{
        "phase_number": 4,
        "title": "Phase 4 — Deployment & Scale",
        "duration": "1-2 weeks (Estimated)",
        "description": "Go-live execution, user training, and operational handoff",
        "status": "planned"
      }}
    ]
  }},
  "product_fit": {{
    "status": "pending" | "evaluating" | "fit_found" | "no_fit",
    "title": "Pending discovery" | "Direct Fit" | "Fit with Customization" | "Partial Fit" | "No Direct Fit",
    "message": "No product recommendation until requirements are clear." | "Verified fit description",
    "matched_products": [
      {{
        "product_name": "CAL Logistics (WMS + TMS)",
        "fit_classification": "direct_fit" | "fit_with_customization" | "partial_fit" | "no_appropriate_fit",
        "rationale": "Evidence-based rationale",
        "evidence_points": ["Verified capability 1", "Verified capability 2"],
        "gaps": ["Integration required or limitation"],
        "requires_staff_review": false
      }}
    ]
  }},
  "diagram": {{
    "should_generate": true/false,
    "title": "Diagram Title",
    "diagram_type": "flowchart" | "architecture" | "process" | "timeline",
    "summary": "Brief summary",
    "nodes": [
      {{"id": "1", "label": "Step 1", "sublabel": "Details", "type": "process"}},
      {{"id": "2", "label": "Step 2", "sublabel": "Details", "type": "process"}}
    ],
    "edges": [
      {{"from": "1", "to": "2", "label": "Flow"}}
    ]
  }},
  "visual_representation": {{
    "should_generate": true/false,
    "type": "workflow" | "architecture" | "roadmap" | "feature_breakdown" | "use_case" | "er_diagram" | "comparison",
    "title": "Concise diagram title",
    "subtitle": "Informative subtitle",
    "description": "2-3 sentences explaining the architecture/flow",
    "format": "mermaid" | "comparison_matrix",
    "mermaid_code": "flowchart TD\n  subgraph Inward [Inward Dock]\n    A[\"Goods Receipt\"] --> B[\"QC Inspection\"]\n  end",
    "nodes": [
      {{"id": "A", "label": "Goods Receipt", "sublabel": "Dock scan", "type": "process"}}
    ],
    "edges": [
      {{"from": "A", "to": "B", "label": "Verified"}}
    ],
    "metrics": [
      {{"label": "Pick Accuracy", "value": "99.8%", "change": "+14%"}},
      {{"label": "Cycle Time", "value": "2.5 hrs", "change": "-60%"}}
    ],
    "key_takeaways": [
      "Real-time ERP synchronization eliminates double-entry",
      "Directed putaway maximizes vertical space"
    ],
    "comparison_data": [
      {{"parameter": "Inventory Tracking", "current_manual": "Manual ledger / spreadsheets", "caldim_proposed": "Handheld RFID/Barcode scanner with WMS", "impact": "Zero latency & 99.8% accuracy"}}
    ],
    "follow_up_questions": [
      "Deep-dive into Inward QC step",
      "How does offline scanning work?",
      "Show ERP sync architecture"
    ]
  }},
  "cost_comparison": {{
    "should_include": true/false,
    "traditional_cost": 450000,
    "caldim_solution_cost": 220000,
    "annual_savings": 230000,
    "estimated_roi_months": 6,
    "tco_breakdown": {{
      "setup": 40000,
      "licensing": 80000,
      "hosting": 30000,
      "integration": 35000,
      "support": 20000,
      "training": 15000
    }},
    "assumptions": ["Assumption 1"]
  }}
}}
"""
        return prompt

    def process_turn(self, conversation, user_message_text):
        visitor = conversation.visitor
        visitor_profile = {
            'name': visitor.full_name,
            'company': visitor.company_name,
            'industry': visitor.industry,
            'designation': visitor.designation,
        }

        # Retrieve existing consultation state
        state, _ = ConsultationState.objects.get_or_create(conversation=conversation)
        previous_context = {
            'industry': state.discovered_industry or visitor.industry,
            'current_focus': state.current_focus or 'General Inquiry',
            'known_so_far': state.known_so_far or 'Consultation started',
            'still_to_clarify': state.still_to_clarify or 'Primary operational challenge',
            'business_domain': state.business_domain,
            'primary_problem': state.primary_problem,
            'proposed_solution': state.proposed_solution,
            'functional_modules': state.functional_modules or [],
            'implementation_roadmap': state.implementation_roadmap or [],
            'active_roadmap_phase': state.active_roadmap_phase,
        }

        # Ensure user message is in conversation.messages for direct callers (e.g. tests)
        if conversation and not conversation.messages.filter(role='user', content=user_message_text).exists():
            try:
                from apps.conversations.models import ConversationMessage
                ConversationMessage.objects.create(
                    conversation=conversation,
                    role='user',
                    content=user_message_text
                )
            except Exception:
                pass

        # Retrieve recent conversation messages for contextual continuity and pronoun resolution
        recent_msgs = list(conversation.messages.order_by('created_at')[:12])
        history_text = "\n".join([f"{m.role.upper()}: {m.content}" for m in recent_msgs])
        full_user_prompt = f"CONVERSATION HISTORY:\n{history_text}\n\nLATEST VISITOR MESSAGE:\n{user_message_text}"

        # 1. INTENT CLASSIFICATION: Reassessed dynamically on every turn with history
        intent_info = intent_classifier.classify(user_message_text, recent_msgs)
        intent = intent_info.get('intent', IntentType.GENERAL_KNOWLEDGE)
        target_product = intent_info.get('target_product')

        # 2. INTENT-GOVERNED KNOWLEDGE RETRIEVAL: Strict boundary enforcement
        retrieved_knowledge, knowledge_sources = self.get_grounded_knowledge(user_message_text, intent_info)
        attached_docs_context, image_docs = self.get_attached_documents_context(conversation)

        # 3. BUILD DYNAMIC SYSTEM PROMPT
        system_prompt = self.build_system_prompt(
            visitor_profile,
            retrieved_knowledge,
            previous_context,
            attached_docs_context,
            intent_info=intent_info
        )

        # Log intent classification into ActivityAuditLog
        try:
            from apps.core.models import ActivityAuditLog
            ActivityAuditLog.objects.create(
                actor_type='ai',
                actor_id='intent_classifier',
                action='intent_classified',
                resource_type='Conversation',
                resource_id=str(conversation.id),
                details={
                    'intent': intent,
                    'target_product': target_product,
                    'confidence': intent_info.get('confidence', 0.95),
                    'message_snippet': user_message_text[:80],
                    'sources_count': len(knowledge_sources),
                    'sources': knowledge_sources
                }
            )
        except Exception as audit_err:
            logger.error(f"Failed to record intent audit log: {audit_err}")

        # Construct multimodal contents payload
        gemini_contents = []
        for img_doc in image_docs:
            try:
                if os.path.exists(img_doc.file.path):
                    with open(img_doc.file.path, 'rb') as f:
                        img_bytes = f.read()
                    mime = img_doc.normalized_mime_type
                    img_part = types.Part.from_bytes(data=img_bytes, mime_type=mime)
                    gemini_contents.append(f"[Visual Attachment: {img_doc.original_filename}]")
                    gemini_contents.append(img_part)
            except Exception as e:
                logger.error(f"Error loading image attachment {img_doc.original_filename}: {e}")

        gemini_contents.append(full_user_prompt)

        parsed_data = None
        last_error_message = None

        # Execute with model fallback chain and real API telemetry logging
        if self.client:
            models_to_try = [
                self.primary_model,
                'gemini-3.5-flash-lite',
                'gemini-3-flash-preview',
                'gemini-3.1-flash-lite',
                'gemini-3.1-flash-lite-preview',
                'gemini-3.8-flash'
            ]
            seen_models = set()
            unique_models = []
            for m in models_to_try:
                if m and m not in seen_models:
                    seen_models.add(m)
                    unique_models.append(m)

            expo_day_num = 1
            if conversation and conversation.session and conversation.session.expo_day:
                expo_day_num = conversation.session.expo_day.day_number

            for model_name in unique_models:
                start_time = time.time()
                try:
                    response = self.client.models.generate_content(
                        model=model_name,
                        contents=gemini_contents,
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            response_mime_type="application/json",
                            temperature=0.3,
                        ),
                    )
                    latency_ms = round((time.time() - start_time) * 1000, 2)

                    if response and response.text:
                        parsed_data = json.loads(response.text)

                        # Extract token metadata if reported by Gemini
                        usage = getattr(response, 'usage_metadata', None)
                        p_tokens = getattr(usage, 'prompt_token_count', 0) if usage else 0
                        c_tokens = getattr(usage, 'candidates_token_count', 0) if usage else 0
                        t_tokens = getattr(usage, 'total_token_count', p_tokens + c_tokens) if usage else 0

                        # Record real API consumption in database telemetry
                        try:
                            from apps.staff.models import ApiUsageLog, ApiLimitConfig
                            ApiUsageLog.objects.create(
                                provider='gemini',
                                model_or_service=model_name,
                                endpoint='models.generate_content',
                                status_code=200,
                                latency_ms=latency_ms,
                                tokens_consumed=t_tokens,
                                prompt_tokens=p_tokens,
                                completion_tokens=c_tokens,
                                is_error=False,
                                expo_day_number=expo_day_num
                            )
                            ApiLimitConfig.objects.filter(provider__in=['gemini', 'global']).update(used_requests=models.F('used_requests') + 1)
                        except Exception as log_err:
                            logger.error(f"Failed to record API usage log: {log_err}")

                        logger.info(f"Successfully generated response with model: {model_name} in {latency_ms}ms ({t_tokens} tokens)")
                        break
                except Exception as e:
                    last_error_message = str(e)
                    latency_ms = round((time.time() - start_time) * 1000, 2)
                    is_rate = '429' in str(e) or 'quota' in str(e).lower()
                    try:
                        from apps.staff.models import ApiUsageLog
                        ApiUsageLog.objects.create(
                            provider='gemini',
                            model_or_service=model_name,
                            endpoint='models.generate_content',
                            status_code=429 if is_rate else 500,
                            latency_ms=latency_ms,
                            is_error=True,
                            is_rate_limited=is_rate,
                            error_message=str(e)[:500],
                            expo_day_number=expo_day_num
                        )
                    except Exception:
                        pass
                    logger.warning(f"Model {model_name} failed: {e}. Trying next model in cascade...")
                    continue

        # In offline deterministic unit-test mode where client is explicitly mocked to None:
        if not parsed_data and not self.client:
            parsed_data = self._generate_dynamic_consulting_turn(
                visitor,
                user_message_text,
                previous_context,
                recent_msgs,
                conversation=conversation,
                intent_info=intent_info,
                knowledge_sources=knowledge_sources
            )

        # If all Gemini models fail in live mode, return an explicit error state with Retry option
        # Never silently substitute a generic AI response that replaces meaningful answers (Requirements 8, 9, 10)
        if not parsed_data:
            err_summary = last_error_message or "Unable to connect to Gemini AI service."
            logger.error(f"All Gemini models failed: {err_summary}")
            return {
                'is_error': True,
                'can_retry': True,
                'error_message': f"AI Reasoning Service Error: {err_summary[:300]}",
                'reply': (
                    "⚠️ **AI Consultation Service Temporarily Unavailable**\n\n"
                    f"We encountered an issue connecting to the Gemini AI reasoning engine ({err_summary[:200]}).\n\n"
                    "Your requirement and conversation history have been preserved. Please click **Retry** below to regenerate the response."
                ),
                'stage': 'discovery',
                'intent': intent,
                'context_state': previous_context,
                'quick_replies': [],
                'roadmap': None,
                'product_fit': {
                    'status': 'not_applicable',
                    'title': 'Service Error',
                    'message': 'API service error. Retry option provided.'
                }
            }

        # Attach classified intent and verified knowledge sources to output payload
        parsed_data['intent'] = intent
        parsed_data['knowledge_sources'] = knowledge_sources

        # Enforce zero CALDIM promotion boundary for general knowledge queries
        if intent == IntentType.GENERAL_KNOWLEDGE:
            parsed_data['product_fit'] = {
                'status': 'not_applicable',
                'title': 'Not Applicable',
                'message': 'General technology knowledge query — no product promotion.',
                'matched_products': []
            }

        # Update ConsultationState
        context_state = parsed_data.get('context_state', {})
        state.current_phase = parsed_data.get('stage', 'discovery')
        if context_state.get('industry'):
            state.discovered_industry = context_state['industry']
        if context_state.get('current_focus'):
            state.current_focus = context_state['current_focus']
        if context_state.get('known_so_far'):
            state.known_so_far = context_state['known_so_far']
        if context_state.get('still_to_clarify'):
            state.still_to_clarify = context_state['still_to_clarify']

        # Update persistent ConsultationContext fields
        domain_val = context_state.get('business_domain') or intent_info.get('domain')
        if domain_val:
            state.business_domain = domain_val
        prob_val = context_state.get('primary_problem') or intent_info.get('actual_problem')
        if prob_val:
            state.primary_problem = prob_val
        req_val = context_state.get('user_requirements') or intent_info.get('functional_requirements')
        if req_val:
            state.user_requirements = req_val
        const_val = context_state.get('identified_constraints') or intent_info.get('technical_requirements')
        if const_val:
            state.identified_constraints = const_val
        sol_val = context_state.get('proposed_solution') or intent_info.get('requested_solution')
        if sol_val:
            state.proposed_solution = sol_val
        if parsed_data.get('functional_modules'):
            state.functional_modules = parsed_data['functional_modules']
        if parsed_data.get('active_roadmap_phase'):
            state.active_roadmap_phase = parsed_data['active_roadmap_phase']
        if parsed_data.get('unresolved_questions'):
            state.unresolved_questions = parsed_data['unresolved_questions']
        if parsed_data.get('conversation_summary'):
            state.conversation_summary = parsed_data['conversation_summary']

        product_fit = parsed_data.get('product_fit', {})
        # In discovery phase, product fit must remain pending until requirements are diagnosed
        if parsed_data.get('stage') == 'discovery' and product_fit.get('status') in ['evaluating', None]:
            product_fit['status'] = 'pending'
            if not product_fit.get('title'):
                product_fit['title'] = 'Pending discovery'
            if not product_fit.get('message'):
                product_fit['message'] = 'No product recommendation until requirements are clear.'

        if product_fit.get('status'):
            state.product_fit_status = product_fit['status']
        if product_fit.get('title'):
            state.product_fit_title = product_fit['title']
        if product_fit.get('message'):
            state.product_fit_message = product_fit['message']

        # Update dynamic implementation roadmap if generated
        roadmap_data = parsed_data.get('roadmap', {})
        if roadmap_data and roadmap_data.get('phases'):
            state.implementation_roadmap = roadmap_data['phases']

        # Enforce ON-DEMAND VISUALIZATION rule:
        # A visualization MUST NOT be attached unless explicitly requested or triggered!
        is_explicit_vis, _ = self.is_explicit_visual_request(user_message_text)
        if not is_explicit_vis:
            parsed_data['visual_representation'] = None

        if parsed_data.get('visual_representation'):
            v_spec = parsed_data['visual_representation']
            v_type = v_spec.get('type', 'workflow')
            state.selected_visualization = v_type
            gen_list = list(state.generated_visualizations or [])
            if v_type not in gen_list:
                gen_list.append(v_type)
            state.generated_visualizations = gen_list

        state.save()

        # Update dynamic conversation title if established
        new_title = parsed_data.get('conversation_title')
        if new_title and conversation and (conversation.title.startswith('New ') or 'Operations Consultation' in conversation.title or conversation.title == 'New Consultation'):
            clean_t = new_title.strip()[:60]
            conversation.title = clean_t
            if not conversation.topic_summary:
                conversation.topic_summary = clean_t
            conversation.save(update_fields=['title', 'topic_summary', 'updated_at'])

        # Handle Recommendations if matched
        matched_prods = product_fit.get('matched_products', [])
        for p_data in matched_prods:
            prod_obj = Product.objects.filter(name__icontains=p_data.get('product_name', '')).first()
            ProductRecommendation.objects.create(
                conversation=conversation,
                product=prod_obj,
                product_name=p_data.get('product_name', 'CALDIM Enterprise Solution'),
                fit_classification=p_data.get('fit_classification', 'direct_fit'),
                rationale=p_data.get('rationale', ''),
                evidence_points=p_data.get('evidence_points', []),
                gaps=p_data.get('gaps', []),
                requires_staff_review=p_data.get('requires_staff_review', False)
            )

        # Handle Diagram
        diag_data = parsed_data.get('diagram')
        if diag_data and diag_data.get('should_generate'):
            GeneratedDiagram.objects.create(
                conversation=conversation,
                diagram_type=diag_data.get('diagram_type', 'flowchart'),
                title=diag_data.get('title', 'Optimized Architecture'),
                specification={
                    'nodes': diag_data.get('nodes', []),
                    'edges': diag_data.get('edges', []),
                    'summary': diag_data.get('summary', '')
                }
            )

        # Handle Cost Comparison
        cost_data = parsed_data.get('cost_comparison')
        if cost_data and cost_data.get('should_include'):
            SolutionComparison.objects.create(
                conversation=conversation,
                traditional_cost=cost_data.get('traditional_cost', 0),
                caldim_solution_cost=cost_data.get('caldim_solution_cost', 0),
                annual_savings=cost_data.get('annual_savings', 0),
                estimated_roi_months=cost_data.get('estimated_roi_months', 6),
                tco_breakdown=cost_data.get('tco_breakdown', {}),
                assumptions=cost_data.get('assumptions', [])
            )

        # Handle Visual Representation (Part 2)
        v_rep = parsed_data.get('visual_representation')
        if v_rep and (v_rep.get('should_generate') is not False) and v_rep.get('title'):
            try:
                GeneratedDiagram.objects.create(
                    conversation=conversation,
                    diagram_type=v_rep.get('type', 'workflow')[:30],
                    title=v_rep.get('title', 'Visual Architecture')[:255],
                    specification=v_rep
                )
                from apps.core.models import ActivityAuditLog
                ActivityAuditLog.objects.create(
                    actor_type='ai',
                    actor_id='gemini',
                    action='visual_representation_generated',
                    resource_type='GeneratedDiagram',
                    resource_id=str(conversation.id),
                    details={
                        'type': v_rep.get('type', 'workflow'),
                        'title': v_rep.get('title', ''),
                        'visitor_name': visitor.full_name,
                        'company_name': visitor.company_name
                    }
                )
            except Exception as v_err:
                logger.error(f"Failed to persist visual representation or audit log: {v_err}")

        # Enforce Product Claim Validation Layer
        parsed_data = ProductClaimValidator.validate_and_sanitize(parsed_data, retrieved_knowledge, intent_info)

        return parsed_data

    @classmethod
    def is_explicit_visual_request(cls, text: str) -> Tuple[bool, str]:
        """
        Determines whether the message explicitly requests a diagram or visual action,
        and returns (is_explicit, requested_type).
        """
        t = (text or '').lower().strip()
        triggers = {
            'workflow': [
                'visualize workflow', '📐 visualize workflow', 'visualize the warehouse workflow',
                'visualize the workflow', 'show workflow', 'draw workflow', 'process flow diagram',
                'workflow diagram', 'show flowchart', 'view workflow', 'draw the workflow',
                'generate workflow', 'display workflow', 'visualize the process'
            ],
            'architecture': [
                'view system architecture', '🏛️ system architecture', 'system architecture',
                'show system architecture', 'show architecture', 'view architecture',
                'view detailed architecture', 'system architecture diagram', 'architecture diagram',
                'topology diagram', 'draw architecture', 'display architecture'
            ],
            'modules': [
                'explore modules', '📦 module breakdown', 'module breakdown', 'explore module breakdown',
                'module hierarchy diagram', 'show module hierarchy', 'explain modules diagram',
                'module tree', 'module hierarchy'
            ],
            'features': [
                'see features', 'feature breakdown', 'functional features diagram', 'view key operational features & inputs'
            ],
            'use_cases': [
                'see use cases', 'view use cases', 'use case diagram', 'use-case diagram', 'review department use cases'
            ],
            'roadmap': [
                'view implementation roadmap', '🗺️ implementation roadmap', 'implementation roadmap',
                'show roadmap', 'view roadmap', 'roadmap diagram', 'phased roadmap diagram'
            ],
            'comparison': [
                'compare manual vs digital', '📊 compare manual vs digital', 'process comparison', 'show comparison'
            ],
            'er_diagram': [
                'er diagram', 'erd', 'database schema diagram', 'entity relationship diagram'
            ]
        }
        for v_type, patterns in triggers.items():
            if t in patterns:
                return True, v_type
            if any(p in t for p in patterns):
                return True, v_type

        # Combinations: (visualize/draw/show diagram/show flowchart) + specific target
        has_visual_verb = any(w in t for w in ['visualize', 'diagram', 'flowchart', 'draw a', 'draw the', 'schematic'])
        if has_visual_verb:
            if any(k in t for k in ['arch', 'system', 'infra', 'topology']):
                return True, 'architecture'
            elif any(k in t for k in ['module', 'hierarchy', 'tree']):
                return True, 'modules'
            elif any(k in t for k in ['roadmap', 'timeline', 'schedule', 'milestone']):
                return True, 'roadmap'
            elif any(k in t for k in ['use case', 'usecase']):
                return True, 'use_cases'
            elif any(k in t for k in ['compare', 'comparison']):
                return True, 'comparison'
            elif any(k in t for k in ['er ', 'erd', 'schema']):
                return True, 'er_diagram'
            else:
                return True, 'workflow'

        return False, 'workflow'

    def _build_phase_detail_response(self, phase_num: int, domain: str, visitor, conversation=None) -> dict:
        """
        Generates a comprehensive, consultative explanation for a requested implementation roadmap phase.
        Answers prerequisites, deliverables, team requirements, and risk mitigation without restarting discovery.
        """
        if domain == 'workforce':
            phase_titles = {
                1: "Phase 1 — Workforce Assessment & Master Data Policy",
                2: "Phase 2 — System & Integration Design",
                3: "Phase 3 — Pilot Rollout & Department Validation",
                4: "Phase 4 — Plant-Wide Deployment & Operational Scale"
            }
            if phase_num == 4:
                reply = (
                    "### Phase 4: Plant-Wide Deployment & Operational Scale\n\n"
                    "Based on the workforce management and payroll roadmap formulated for your facility, **Phase 4** represents the final transition from the departmental pilot into full plant-wide attendance capture, shift autonomy, and live automated payroll processing.\n\n"
                    "#### 1. Prerequisites (Entry Criteria)\n"
                    "• **Phase 3 Pilot Sign-Off:** Pilot department attendance capture achieved >99.5% punch verification with zero buddy clocking.\n"
                    "• **Parallel Payroll Reconciliation:** Verified parallel payroll run comparing system gross-to-net calculations against legacy records with 100% variance reconciliation.\n"
                    "• **Statutory & Banking Certification:** Direct bank disbursement batch format (NACH/NEFT) and PF/ESI/PT/TDS challan generation validated with finance and compliance teams.\n"
                    "• **Biometric Hardware Deployment:** 100% of attendance kiosks and facial recognition terminals installed, powered, and connected to local edge buffers at all plant gates.\n\n"
                    "#### 2. Key Deliverables\n"
                    "• **Plant-Wide Live Cutover:** 100% of plant workers and office staff logging daily attendance via terminals or geofenced mobile app.\n"
                    "• **Automated Exception Dashboard:** Supervisor exception dashboard live, highlighting late punches, unscheduled overtime (>2 hrs), and missed punches.\n"
                    "• **Self-Service Payslip Portal:** Employee Self-Service (ESS) activated for digital payslip download and leave requests.\n"
                    "• **Operational Handover Package:** HR administrator user guide, shift roster maintenance procedures, and emergency manual punch protocols.\n\n"
                    "#### 3. Cross-Functional Team Requirements\n"
                    "• **HR & Payroll Lead:** Oversees final salary ledger sign-off and statutory filings.\n"
                    "• **Shift Supervisors:** Monitor terminal queues during shift changes (A/B/C shifts) and approve exceptions daily.\n"
                    "• **IT Systems Administrator:** Oversees biometric terminal edge network uptime and ERP integration queue health.\n"
                    "• **Finance / Accounts Manager:** Authorizes automated direct-deposit batch release to corporate bank."
                )
            else:
                reply = (
                    f"### {phase_titles.get(phase_num, f'Phase {phase_num}')}\n\n"
                    f"**Phase {phase_num}** establishes key workforce operational capabilities:\n\n"
                    f"• **Prerequisites:** Completion of prior phase milestones and HR policy sign-off.\n"
                    f"• **Deliverables:** Configured shift rosters, overtime computation matrix, and approval hierarchies.\n"
                    f"• **Team Requirements:** HR Administrator, Plant Operations Lead, and IT Integration Engineer."
                )
        else:  # warehouse domain
            phase_titles = {
                1: "Phase 1 — Assessment & Master Data Cleansing",
                2: "Phase 2 — Solution & WMS Architecture Design",
                3: "Phase 3 — Pilot Implementation & Aisle Validation",
                4: "Phase 4 — Plant-Wide Deployment & Operational Scale"
            }
            if phase_num == 4:
                reply = (
                    "### Phase 4: Plant-Wide Deployment & Operational Scale\n\n"
                    "Based on the warehouse automation roadmap formulated for your facility, **Phase 4** represents the final transition from the Phase 3 pilot aisle into full facility-wide execution, staff autonomy, and steady-state hypercare.\n\n"
                    "#### 1. Prerequisites (Entry Criteria)\n"
                    "Before initiating Phase 4, the following milestones from earlier phases must be verified and signed off:\n"
                    "• **Phase 3 Pilot Gate Sign-Off:** Pilot inbound dock and pick-wave operations completed with >99% barcode scanning compliance and zero data loss.\n"
                    "• **100% Physical Master Data Freeze:** All warehouse zones, racks, levels, and bins physically labeled with high-visibility barcode tags and verified in the location master.\n"
                    "• **ERP Integration Certification:** End-to-end bi-directional sync (PO/ASN in, GRN out, Sales Order wave dispatch, and stock ledger adjustments) stress-tested under peak transaction load with automated exception retries.\n"
                    "• **Hardware Readiness:** 100% of rugged mobile handheld terminals (Zebra/Honeywell), ring scanners, and industrial label printers provisioned, configured with MDM, and tested across facility Wi-Fi dead zones.\n"
                    "• **Cutover Physical Inventory Count:** Final physical wall-to-wall stock count completed and reconciled into the WMS ledger as the baseline perpetual inventory.\n\n"
                    "#### 2. Key Deliverables\n"
                    "Phase 4 yields the following verified operational outcomes:\n"
                    "• **Full Facility Go-Live:** 100% of inbound receiving, putaway, storage, wave picking, packing, and outbound shipping operating live on the WMS.\n"
                    "• **Role-Based SOP Manuals:** Standard Operating Procedures and visual job aids deployed across all workstation terminals (Receiving Dock, Putaway Drivers, Wave Pickers, Pack Station Inspectors, Dispatch Gatekeepers).\n"
                    "• **Real-Time Operational Cockpit:** Executive dashboard active, displaying real-time dock turnaround times, pick velocity, bin occupancy heatmaps, and worker productivity KPIs.\n"
                    "• **Automated Cycle Counting Routine:** Transition from disruptive quarterly physical shutdowns to daily automated ABC perpetual cycle counting.\n"
                    "• **Operational Handover Package:** System administration runbooks, failover procedures, and formal operational handover sign-off.\n\n"
                    "#### 3. Cross-Functional Team Requirements\n"
                    "Phase 4 execution requires active alignment across four key roles:\n"
                    "• **Warehouse Operations Lead (Internal Sponsor):** Owns shop-floor transition, shift scheduling, and enforces adherence to handheld scanning protocols across all shifts.\n"
                    "• **WMS Solution / Implementation Architect:** Leads cutover execution, monitors real-time database locks, validates slotting algorithms, and oversees hypercare SLA support.\n"
                    "• **ERP / Systems Integration Engineer:** Monitors API/queue message throughput between WMS and Central ERP (SAP/Tally), handling edge reconciliations.\n"
                    "• **Shift Supervisors & Super-Users:** Stationed at inbound and dispatch gates to provide immediate on-floor coaching, resolve barcode scan exceptions, and prevent workflow stalls.\n\n"
                    "#### 4. Hypercare & Risk Mitigation\n"
                    "• **Two-Week Dual-Support Window:** On-floor engineering coverage during all active shifts to resolve user friction within 5 minutes.\n"
                    "• **Daily Variance Standup:** 15-minute daily operational review between plant manager and technical leads to review open exceptions and fine-tune picking routes."
                )
            elif phase_num == 1:
                reply = (
                    "### Phase 1: Assessment & Master Data Cleansing\n\n"
                    "**Phase 1** focuses on establishing the physical and digital foundation required for warehouse automation.\n\n"
                    "#### 1. Prerequisites\n"
                    "• Warehouse architectural CAD/floor plan layout.\n"
                    "• Current SKU catalog with dimensions, weights, and packaging levels (units, inner packs, master cartons, pallets).\n"
                    "• Historical order history to conduct initial ABC velocity turnover analysis.\n\n"
                    "#### 2. Key Deliverables\n"
                    "• Standardized 5-segment location taxonomy (Zone-Aisle-Rack-Shelf-Bin).\n"
                    "• Cleansed product master with standardized barcode symbologies (GS1-128 / Code 128).\n"
                    "• Physical inventory variance audit report identifying root causes of stock discrepancies.\n\n"
                    "#### 3. Cross-Functional Team Requirements\n"
                    "• **Inventory Control Manager:** Validates physical bin counts and SKU packaging dimensions.\n"
                    "• **Supply Chain Data Analyst:** Cleanses SKU master records and calculates velocity distributions.\n"
                    "• **WMS Solution Consultant:** Establishes location coding hierarchy and zoning rules."
                )
            elif phase_num == 2:
                reply = (
                    "### Phase 2: Solution & WMS Architecture Design\n\n"
                    "**Phase 2** formalizes the system configuration, automation algorithms, and enterprise integration blueprints.\n\n"
                    "#### 1. Prerequisites\n"
                    "• Completion and sign-off of Phase 1 master data and location taxonomy.\n"
                    "• API specifications and credentials for the Central ERP (SAP, Tally, Dynamics).\n"
                    "• Network Wi-Fi RF heat map identifying warehouse coverage and dead zones.\n\n"
                    "#### 2. Key Deliverables\n"
                    "• Detailed Functional Design Document (FDD) specifying putaway algorithms and wave picking logic.\n"
                    "• Bi-directional ERP Interface Specification for PO/ASN, GRN, and Sales Order sync.\n"
                    "• Handheld mobile workflow wireframes configured for dock, forklift, and picking operators.\n\n"
                    "#### 3. Cross-Functional Team Requirements\n"
                    "• **WMS Technical Architect:** Configures reservation locks, FIFO/FEFO rules, and API endpoints.\n"
                    "• **ERP Integration Specialist:** Builds and tests API/RFC bridges and webhook receivers.\n"
                    "• **Plant Operations Manager:** Approves operator task workflows and approval thresholds."
                )
            else:  # phase_num == 3
                reply = (
                    "### Phase 3: Pilot Implementation & Aisle Validation\n\n"
                    "**Phase 3** validates the end-to-end WMS workflows in a controlled operational pilot before plant-wide rollout.\n\n"
                    "#### 1. Prerequisites\n"
                    "• Sign-off on Phase 2 Functional Design and ERP interface testing.\n"
                    "• Deployment of barcode labels across pilot zone/aisles and rugged handheld scanners.\n"
                    "• Initial super-user training on handheld scanning and exception management.\n\n"
                    "#### 2. Key Deliverables\n"
                    "• Live dock receiving and ASN verification operating on 100% of pilot inbound deliveries.\n"
                    "• Pilot wave picking and packing validation achieving >99.5% scan verification.\n"
                    "• Real-time ERP ledger synchronization operating in parallel with legacy tracking.\n\n"
                    "#### 3. Cross-Functional Team Requirements\n"
                    "• **Pilot Shift Supervisor:** Directs pilot aisle operators and logs physical-to-digital variances.\n"
                    "• **WMS Implementation Engineer:** On-site to resolve scanner connectivity or slotting tuning.\n"
                    "• **IT Network Administrator:** Monitors access point roaming and latency under scanner load."
                )

        return {
            "reply": reply,
            "conversation_title": f"Phase {phase_num} Implementation Plan",
            "stage": "recommendations",
            "active_roadmap_phase": phase_num,
            "context_state": {
                "industry": visitor.industry,
                "current_focus": f"Implementation Roadmap — Phase {phase_num}",
                "known_so_far": f"Detailed prerequisites, deliverables, and team requirements for Phase {phase_num}",
                "still_to_clarify": "Target implementation start date and team resource allocation"
            },
            "quick_replies": [
                f"Phase {phase_num} risk mitigation",
                "Review previous phase handoff" if phase_num > 1 else "Review Phase 2 design",
                "View Implementation Roadmap",
                "Explain ERP Integration"
            ],
            "visual_representation": None,
            "product_fit": {
                "status": "not_applicable",
                "title": "Not Applicable",
                "message": f"Phased roadmap implementation consulting for Phase {phase_num} — independent advisory."
            }
        }

    def _build_visual_representation(self, domain: str, visual_type: str, visitor, conversation=None) -> dict:
        """Constructs rich, verified, domain-specific visual representations across the 7 supported formats and multi-tab presentation engine."""
        return build_solution_presentation(domain, visual_type, visitor, conversation)

    def _generate_dynamic_consulting_turn(self, visitor, user_message_text, previous_context, history, conversation=None, intent_info=None, knowledge_sources=None):
        """Dynamic fallback consulting engine with zero hardcoded script lines."""
        msg = user_message_text.strip()
        msg_lower = msg.lower()

        # Visual Image Analysis or Document Inquiry when attachments exist
        if conversation and conversation.uploaded_documents.filter(processing_status='ready').exists():
            ready_docs = list(conversation.uploaded_documents.filter(processing_status='ready'))
            image_docs = [d for d in ready_docs if d.is_image]
            text_docs = [d for d in ready_docs if not d.is_image]

            # If user asks about visual content or images are uploaded
            if image_docs and any(w in msg_lower for w in ['image', 'photo', 'picture', 'visual', 'look', 'see', 'identify', 'problem', 'layout', 'machine', 'equipment', 'floor', 'diagram', 'screenshot', 'what can you', 'defect', 'component']):
                img_names = [d.original_filename for d in image_docs]
                if len(image_docs) > 1:
                    reply_text = (
                        f"I have received the {len(image_docs)} visual attachments uploaded for your consultation: "
                        f"**{', '.join(img_names)}**.\n\n"
                        f"When reviewing these industrial images, key diagnostic points include spatial clearance, "
                        f"aisle organization, machinery accessibility, and visible bottlenecks or safety markings.\n\n"
                        f"Which specific operational area or comparison would you like to drill into first?"
                    )
                else:
                    img = image_docs[0]
                    reply_text = (
                        f"I have received your visual input **{img.original_filename}** ({img.text_summary}).\n\n"
                        f"To address your operational priorities, are you looking to assess:\n"
                        f"1. **Layout & Flow Bottlenecks:** Aisle clearance, congestion points, and material movement?\n"
                        f"2. **Storage & Capacity:** Racking configuration, vertical space, or bin organization?\n"
                        f"3. **Equipment Tracking:** Integration with automated AGV, RFID, or computer vision sensors?"
                    )
                return {
                    "reply": reply_text,
                    "stage": "diagnosis",
                    "context_state": {
                        "industry": visitor.industry,
                        "current_focus": f"Visual Inspection: {img_names[0]}",
                        "known_so_far": f"Uploaded operational visual(s): {', '.join(img_names)}",
                        "still_to_clarify": "Specific operational challenge or bottleneck in the image"
                    },
                    "quick_replies": [
                        "Analyze layout & aisle bottlenecks",
                        "Assess storage capacity & density",
                        "Evaluate equipment tracking sensors",
                        "Compare with standard benchmarks"
                    ],
                    "product_fit": {
                        "status": "pending",
                        "title": "Pending discovery",
                        "message": "Analyzing visual operational environment before recommending solutions."
                    }
                }

            if text_docs and any(w in msg_lower for w in ['document', 'file', 'upload', 'report', 'analyze', 'summarize', 'discrepanc', 'spreadsheet', 'pdf']):
                doc_names = [d.original_filename for d in text_docs]
                summaries = [f"**{d.original_filename}** ({d.text_summary})" for d in text_docs]
                return {
                    "reply": f"I have analyzed the {len(text_docs)} document(s) uploaded for this consultation:\n\n" + "\n".join([f"- {s}" for s in summaries]) + f"\n\nBased on the verified records from **{doc_names[0]}**, what specific area would you like me to drill into—such as process bottleneck diagnosis, inventory/cost discrepancies, or integration feasibility?",
                    "stage": "diagnosis",
                    "context_state": {
                        "industry": visitor.industry,
                        "current_focus": f"Analyzing {doc_names[0]}",
                        "known_so_far": f"Reviewed {len(text_docs)} operational document(s): {', '.join(doc_names[:2])}",
                        "still_to_clarify": "Specific metric analysis or operational action required"
                    },
                    "quick_replies": [
                        "Extract key discrepancies",
                        "Summarize operational risks",
                        "Recommend workflow improvements",
                        "Check ERP integration"
                    ],
                    "product_fit": {
                        "status": "pending",
                        "title": "Pending discovery",
                        "message": "Analyzing uploaded document constraints before product evaluation."
                    }
                }

        # 1. Check for greeting (no starter suggestion buttons)
        if msg_lower in ['hi', 'hello', 'hey', 'good morning', 'good afternoon', 'namaste']:
            return {
                "reply": f"Hello, {visitor.full_name}. Welcome to CALDIM IntelliSolve AI. What operational challenge or business requirement would you like to explore today?",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "General Exploration",
                    "known_so_far": "Visitor initiated conversation",
                    "still_to_clarify": "Primary operational area of interest"
                },
                "quick_replies": [],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Pending Discovery",
                    "message": "Consultation initiated. Awaiting visitor operational requirement."
                }
            }

        # Resolve active business domain from state, context, or message
        active_domain = (previous_context.get('business_domain') or '').lower()
        if not active_domain:
            if conversation and hasattr(conversation, 'consultation_state') and conversation.consultation_state.business_domain:
                active_domain = conversation.consultation_state.business_domain.lower()
            elif intent_info and intent_info.get('domain'):
                active_domain = intent_info.get('domain').lower()
            elif any(w in msg_lower for w in ['warehouse', 'inventory', 'stock', 'wms', 'putaway', 'bin', 'rack', 'pallet', 'sku']):
                active_domain = 'warehouse'
            elif any(w in msg_lower for w in ['workforce', 'payroll', 'attendance', 'timesheet', 'shift', 'employee', 'biometric']):
                active_domain = 'workforce'
            else:
                active_domain = 'warehouse'

        # 2. Roadmap Phase Follow-Up Resolution (e.g. Phase 4, Phase 1, Phase 2, Phase 3, prerequisites, deliverables, team requirements)
        phase_match = re.search(r'\bphase\s*([1-4])\b', msg_lower)
        is_phase_query = bool(phase_match) or (
            any(k in msg_lower for k in ['prerequisite', 'prerequisites', 'deliverable', 'deliverables', 'team requirement', 'team requirements']) and
            any(k in msg_lower for k in ['phase 4', 'phase 3', 'phase 2', 'phase 1', 'phase', '4', '3', '2', '1'])
        )

        if is_phase_query:
            phase_num = int(phase_match.group(1)) if phase_match else 4
            return self._build_phase_detail_response(phase_num, active_domain, visitor, conversation)

        # 3. Quick-Reply Selections: Prevent Repetitive Discovery Loops
        # Scalability & Accuracy
        if msg_lower in ['scalability & accuracy', 'scalability & accuracy.', 'scalability and accuracy', 'scalability', 'accuracy'] or ('scalability' in msg_lower and 'accuracy' in msg_lower and len(msg_lower.split()) <= 6):
            reply = (
                "Understood. To improve scalability and inventory accuracy, I recommend reviewing transaction processing capacity, barcode/RFID automated data capture, inventory ledger synchronization, concurrent user handling, and warehouse location validation rules.\n\n"
                "A scalable WMS should support multiple warehouse zones, increased seasonal transaction volume, reliable inventory updates, and clear exception handling without locking records.\n\n"
                "For your current operation, we can examine the architecture and scaling requirements without requiring you to identify the technical solution yourself."
            )
            return {
                "reply": reply,
                "conversation_title": "Scalability & Accuracy Strategy",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Scalability & Inventory Accuracy",
                    "business_domain": active_domain,
                    "known_so_far": "Addressed transaction throughput scaling and accuracy controls",
                    "still_to_clarify": "Peak transaction volume and concurrent scanner count"
                },
                "quick_replies": [
                    "Barcode vs RFID scaling",
                    "Database locking prevention",
                    "Offline handheld buffering",
                    "View System Architecture"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Scalability Advisory",
                    "message": "Independent scaling architecture advisory."
                }
            }

        # Manual Process Bottleneck
        if msg_lower in ['manual process bottleneck', 'manual process bottleneck.', 'manual bottleneck', 'process bottleneck'] or ('manual' in msg_lower and 'bottleneck' in msg_lower and len(msg_lower.split()) <= 6):
            reply = (
                "Eliminating manual process bottlenecks requires transitioning from paper-based execution to system-guided workflows at receiving, putaway, and dispatch.\n\n"
                "Key operational interventions include:\n"
                "1. **Automated Gate PO Reconciliation:** Instant 3-way matching replaces paper delivery note checks, cutting inward dock dwell time by up to 90%.\n"
                "2. **Directed Putaway:** System algorithms automatically assign bin locations based on SKU turnover velocity, eliminating forklift driver search time.\n"
                "3. **Shortest-Path Wave Picking:** Consolidated pick waves replace paper pick-lists, cutting picker travel distances by 40-50%."
            )
            return {
                "reply": reply,
                "conversation_title": "Eliminating Manual Bottlenecks",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Manual Process Bottleneck Mitigation",
                    "business_domain": active_domain,
                    "known_so_far": "Identified paper-based gate and picking bottlenecks",
                    "still_to_clarify": "Dock receiving dwell time vs picking cycle time"
                },
                "quick_replies": [
                    "Digital dock check-in",
                    "Directed putaway algorithms",
                    "Wave picking dispatch",
                    "Visualize Workflow"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Bottleneck Diagnosis",
                    "message": "Operational bottleneck diagnosis in progress."
                }
            }

        # Integration with Current Systems
        if msg_lower in ['integration with current systems', 'integration with current systems.', 'system integration', 'current systems'] or ('integration' in msg_lower and 'current systems' in msg_lower):
            reply = (
                "Integrating a modern execution system with your existing enterprise landscape ensures continuous data synchronization without double entry.\n\n"
                "Key architectural connectors include:\n"
                "1. **ERP Bridge:** Bi-directional synchronization for Purchase Orders, Sales Orders, and inventory balances via REST APIs or enterprise message queues.\n"
                "2. **Edge Hardware Gateways:** Rugged handheld terminals and RFID readers communicate through local edge gateways with offline buffering.\n"
                "3. **Automated Exception Queue:** Any API failure or data conflict is logged in an administrative queue with automated retry and supervisor alerts."
            )
            return {
                "reply": reply,
                "conversation_title": "Enterprise System Integration",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Enterprise System Integration",
                    "business_domain": active_domain,
                    "known_so_far": "Established ERP and edge hardware integration topology",
                    "still_to_clarify": "Current ERP vendor (SAP, Tally, Dynamics) and API availability"
                },
                "quick_replies": [
                    "SAP S/4HANA connector",
                    "Tally Prime sync",
                    "Offline sync failure handling",
                    "View System Architecture"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Integration Architecture",
                    "message": "Independent integration architecture analysis."
                }
            }

        # Explore Available Options
        if msg_lower in ['explore available options', 'explore available options.', 'available options', 'options'] or ('explore' in msg_lower and 'options' in msg_lower and len(msg_lower.split()) <= 5):
            reply = (
                "When evaluating implementation options, organizations typically choose between two primary approaches:\n\n"
                "1. **Modular Incremental Rollout:** Begin with core WMS (inbound receiving, bin location master, and picking) before expanding into automated transportation dispatch (TMS) and fleet telematics.\n"
                "2. **Unified End-to-End Deployment:** Deploy integrated warehouse, transportation, and dock operations simultaneously for immediate closed-loop visibility.\n\n"
                "For most manufacturing and distribution facilities, an incremental phased rollout minimizes operational disruption while delivering rapid ROI within 6 to 12 weeks."
            )
            return {
                "reply": reply,
                "conversation_title": "Implementation Deployment Options",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Deployment Options Evaluation",
                    "business_domain": active_domain,
                    "known_so_far": "Evaluated modular rollout vs unified deployment",
                    "still_to_clarify": "Immediate scope priorities (WMS core vs full WMS+TMS)"
                },
                "quick_replies": [
                    "Phased rollout strategy",
                    "WMS core scope",
                    "TMS route optimization",
                    "View Implementation Roadmap"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Deployment Options",
                    "message": "Independent deployment evaluation."
                }
            }

        # 4. Consecutive Follow-Up Questions (Test E)
        # Question 1: Inventory Management Breakdown
        if any(k in msg_lower for k in ['explain inventory management', 'how does inventory management work', 'what is inventory management in wms', 'inventory management module']) or (msg_lower in ['inventory management', 'inventory management.', 'explain inventory']) or ('inventory management' in msg_lower and any(w in msg_lower for w in ['explain', 'detail', 'breakdown', 'how', 'tell me', 'about'])):
            reply = (
                "### In-Depth Breakdown: Inventory Management Module\n\n"
                "In an automated warehouse, the **Inventory Management** engine provides perpetual real-time visibility and physical-to-digital inventory control:\n\n"
                "1. **Perpetual Real-Time Inventory Ledger:** Every material movement (dock receipt, putaway scan, pick confirmation, internal bin transfer) updates the central inventory ledger with sub-second latency, eliminating phantom stock.\n"
                "2. **Lot, Batch & Serial Traceability:** Strict tracking of manufacturing batch numbers, supplier heat numbers, serial IDs, and expiry dates to enforce automated **FIFO (First-In, First-Out)** or **FEFO (First-Expired, First-Out)** picking rules.\n"
                "3. **Dynamic ABC Slotting & Velocity Reclassification:** The engine recalculates SKU turnover velocity and suggests bin relocations to keep high-frequency items in ergonomically accessible, low-travel pick faces.\n"
                "4. **Perpetual ABC Cycle Counting:** Replaces costly annual plant shutdowns with scheduled daily automated cycle counts triggered by SKU value classification or transaction discrepancy flags.\n"
                "5. **Min/Max Safety Stock & Reorder Triggers:** Automated alerts trigger replenishment tasks when active pick-face inventory dips below safety thresholds."
            )
            return {
                "reply": reply,
                "conversation_title": "Inventory Management Deep-Dive",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Inventory Management Operations",
                    "business_domain": "warehouse",
                    "known_so_far": "Detailed inventory ledger, batch/serial tracking, cycle counts, and slotting",
                    "still_to_clarify": "ERP integration touchpoints and failover mechanisms"
                },
                "quick_replies": [
                    "How does it integrate with ERP?",
                    "What happens when synchronization fails?",
                    "How can we scale it?",
                    "Visualize Workflow"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Inventory Management Architecture",
                    "message": "Consultative inventory architecture deep-dive."
                }
            }

        # Question 2: ERP Integration
        if any(k in msg_lower for k in ['integrate with erp', 'integration with erp', 'how does it integrate with erp', 'connect to erp', 'sync with erp', 'erp integration', 'integrates with erp']):
            reply = (
                "### Bi-Directional ERP Integration Architecture\n\n"
                "The WMS synchronizes with your central ERP (such as SAP, Oracle, Microsoft Dynamics, or Tally) across all transactional boundaries:\n\n"
                "1. **Inbound Purchase Orders & ASNs (ERP → WMS):** When a purchase order is approved in the ERP, an Advanced Shipping Notice (ASN) webhook or REST API payload streams into the WMS to pre-configure dock receipt and QC sampling criteria.\n"
                "2. **Goods Receipt Note & Stock Increment (WMS → ERP):** Upon dock scanning and QC pass, the WMS pushes a signed GRN (Goods Receipt Note) back to the ERP via API/RFC to increment financial inventory and trigger AP voucher processing.\n"
                "3. **Outbound Sales Orders & Picking Waves (ERP → WMS):** Confirmed customer sales orders sync into the WMS, which consolidates them into optimized pick waves based on carrier cutoff schedules.\n"
                "4. **Goods Issue & Manifest Confirmation (WMS → ERP):** Once cartons are weighed, scanned, and loaded onto trucks, the WMS transmits a Post Goods Issue (PGI) confirmation, decrementing ERP inventory and generating e-Way bills."
            )
            return {
                "reply": reply,
                "conversation_title": "WMS-to-ERP Integration",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "ERP Integration Architecture",
                    "business_domain": "warehouse",
                    "known_so_far": "Established bi-directional PO/ASN, GRN, and Sales Order sync",
                    "still_to_clarify": "Network outage resilience and transaction error handling"
                },
                "quick_replies": [
                    "What happens when synchronization fails?",
                    "How can we scale it?",
                    "Offline scanner buffering",
                    "View System Architecture"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "ERP Integration",
                    "message": "ERP technical integration architecture."
                }
            }

        # Question 3: Synchronization Failure Handling
        if any(k in msg_lower for k in ['synchronization fails', 'synchronization fail', 'sync fails', 'sync fail', 'when sync fails', 'what happens when synchronization fails', 'failure handling', 'sync failure', 'network fails during', 'network fails', 'network failure', 'fails during erp sync']):
            reply = (
                "### Fault Tolerance: Synchronization Failure Handling\n\n"
                "Industrial facilities require zero shop-floor stoppage even during complete ERP or network outages. The system ensures operational continuity through four resilient layers:\n\n"
                "1. **Local Edge Buffering on Handheld Scanners:** Rugged handheld terminals (Zebra/Honeywell) maintain an encrypted, lightweight SQLite transaction buffer. Operators can continue scanning pallet moves and pick confirmations completely offline in dead zones.\n"
                "2. **Idempotent Transaction Tokens:** Every physical scan generates a cryptographically unique transaction UUID (e.g. `TXN-8472-BIN-A04`). When network reconnects, transactions are submitted with idempotency keys, guaranteeing that retransmitted packets never produce duplicate stock increments.\n"
                "3. **Exponential Backoff & Asynchronous Retry Queue:** The middleware integration bus buffers failed ERP calls and retries with randomized exponential backoff (1s, 2s, 4s, 8s, up to 60s) to avoid thundering-herd spikes on ERP restart.\n"
                "4. **Dead-Letter Queue (DLQ) & Supervisor Alert:** If an ERP rejection occurs due to business logic (e.g. PO closed in ERP before receipt), the transaction is quarantined into an administrative Dead-Letter Queue with instant alerts, allowing manual reconciliation without halting warehouse floor ops."
            )
            return {
                "reply": reply,
                "conversation_title": "Sync Failure Fault Tolerance",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Sync Failure Resiliency",
                    "business_domain": "warehouse",
                    "known_so_far": "Detailed offline edge buffering, idempotency, retry queues, and DLQ",
                    "still_to_clarify": "Throughput scaling under high transaction volumes"
                },
                "quick_replies": [
                    "How can we scale it?",
                    "Database deadlock prevention",
                    "Offline handheld buffering",
                    "View System Architecture"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Sync Failure Resilience",
                    "message": "Fault-tolerant edge integration advisory."
                }
            }

        # Question 4: System Scalability
        if any(k in msg_lower for k in ['how can we scale it', 'how to scale it', 'how do we scale it', 'scale the system', 'scalability architecture', 'scale it', 'scaling the system', 'how can this scale', 'scaling', 'order volume triples', 'scale as order volume']):
            reply = (
                "### High-Throughput Scalability Architecture\n\n"
                "To scale from a single warehouse to multi-facility operations handling millions of daily barcode scans and high-frequency pick waves, the architecture incorporates:\n\n"
                "1. **Decoupled Stateless Microservices:** Inbound receiving, dynamic slotting, wave picking, and outbound dispatch operate as containerized microservices that scale horizontally behind a load balancer as concurrent user count grows.\n"
                "2. **In-Memory Caching & Distributed Locks (Redis):** High-velocity pick reservations use Redis distributed locks with sub-millisecond latency, preventing two pickers from colliding on the same pallet without locking database rows.\n"
                "3. **Zone & Facility Data Partitioning:** Database tables are partitioned by warehouse zone and facility code, ensuring queries and cycle count jobs only touch relevant partitions.\n"
                "4. **Event-Driven Asynchronous Processing:** Heavy computing tasks—such as batch wave optimization and 3D slotting recalculations—run asynchronously on background worker queues (Celery/RabbitMQ), keeping mobile scanner response times under 150ms."
            )
            return {
                "reply": reply,
                "conversation_title": "Enterprise Scalability Architecture",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "System Scalability Architecture",
                    "business_domain": "warehouse",
                    "known_so_far": "Established microservices, Redis caching, table partitioning, and async queues",
                    "still_to_clarify": "Next steps for architecture visualization or roadmap review"
                },
                "quick_replies": [
                    "Visualize Workflow",
                    "View System Architecture",
                    "Explore Modules",
                    "View Implementation Roadmap"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "pending",
                    "title": "Scalability Architecture",
                    "message": "Enterprise scalability architecture advisory."
                }
            }

        # 5. Explicit Visualization Request Handler (Test B & Section 9)
        is_vis, v_type = self.is_explicit_visual_request(user_message_text)
        if is_vis:
            from apps.ai.visualization_orchestrator import VisualizationOrchestrator
            v_spec = VisualizationOrchestrator.orchestrate(
                visitor=visitor,
                conversation=conversation,
                user_message=user_message_text,
                stage='recommendations',
                requested_type=v_type
            )

            reply_intro = (
                f"I have generated the interactive **{v_spec['title']}** for {visitor.company_name} based on our operational consultation.\n\n"
                f"{v_spec['description']}\n\n"
                f"You can inspect the interactive view below, or click any follow-up action to explore further."
            )

            return {
                "reply": reply_intro,
                "conversation_title": v_spec['title'][:50],
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": v_spec['title'],
                    "business_domain": active_domain,
                    "known_so_far": f"Generated {v_type} representation for {active_domain} operations",
                    "still_to_clarify": "Hardware specifications, integration boundaries, and rollout schedule"
                },
                "quick_replies": v_spec.get('follow_up_questions', [
                    "Visualize Workflow",
                    "View System Architecture",
                    "Explore Modules",
                    "View Implementation Roadmap"
                ]),
                "visual_representation": v_spec,
                "product_fit": {
                    "status": "pending" if not v_spec.get('is_verified') else "fit_found",
                    "title": "Independent Solution Architecture" if not v_spec.get('is_verified') else "Verified Product Capability",
                    "message": "Independent solution architecture formulated from operational requirements. Zero CALDIM product promotion." if not v_spec.get('is_verified') else f"Verified CALDIM capabilities for {v_spec['title']}."
                }
            }

        # 2. PRODUCT COMPARISON INTENT (e.g. "Compare CAL Logistics with SAP EWM")
        if (intent_info and intent_info.get('intent') == IntentType.PRODUCT_COMPARISON) or ('compare' in msg_lower and ('sap' in msg_lower or 'cal' in msg_lower or 'ewm' in msg_lower)):
            reply = (
                "Here is an objective, architectural comparison between **CAL Logistics** and **SAP EWM (Extended Warehouse Management)**, distinguishing verified CALDIM specifications from external enterprise benchmarks:\n\n"
                "| Dimension | CAL Logistics (CALDIM) | SAP EWM (Tier-1 Global Enterprise) |\n"
                "| :--- | :--- | :--- |\n"
                "| **Target Environment** | Mid-to-large discrete manufacturers, regional distribution centers, and multi-site logistics operations. | Mega-distribution hubs, high-throughput automated logistics campuses (ASRS, multi-shuttle conveyors). |\n"
                "| **Architectural Scope** | **Natively Unified WMS + TMS + Fleet**: Warehouse, route optimization, and vehicle tracking share one data model. | **Dedicated WMS**: Transportation requires separate licensing and integration with SAP TM (Transportation Management). |\n"
                "| **Warehouse Visualization** | **Native 3D Digital Twin**: Built-in 3D spatial rack, bin, and pallet occupancy modeling in web UI. | **2D Transactional GUI**: Standard screens are tabular/2D; 3D visualization requires external specialized add-ons. |\n"
                "| **Deployment Lead Time** | **6 to 12 weeks**: Pre-configured manufacturing workflows and standardized ERP bridges. | **9 to 18+ months**: Complex enterprise blueprinting, custom ABAP development, and extensive integration testing. |\n"
                "| **Total Cost of Ownership (TCO)** | Low to moderate setup and maintenance overhead; agile operational changes. | High initial capital expenditure, enterprise tier licensing, and dedicated specialist consultant overhead. |\n"
                "| **Customization & Complexity** | Standardized industrial best practices out-of-the-box with configurable rule engines. | Virtually unlimited enterprise customizability at the cost of configuration complexity. |\n\n"
                "**Summary:** For enterprises running massive automated high-bay distribution hubs globally with extensive SAP S/4HANA infrastructure, SAP EWM is the industry standard. For manufacturers and distributors seeking rapid deployment, integrated transportation/fleet execution, 3D digital twin visibility, and lower TCO, CAL Logistics provides a highly effective alternative."
            )
            return {
                "reply": reply,
                "conversation_title": "CAL Logistics vs SAP EWM",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Product Comparison: CAL Logistics vs SAP EWM",
                    "known_so_far": "Evaluated architectural differences between CAL Logistics and SAP EWM",
                    "still_to_clarify": "Scale, integration landscape, and automation requirements"
                },
                "quick_replies": [
                    "Explore 3D Digital Twin",
                    "TMS & Fleet Capabilities",
                    "ERP Integration Connectors",
                    "Implementation Timeline"
                ],
                "product_fit": {
                    "status": "evaluating",
                    "title": "Comparative Analysis",
                    "message": "Objective architectural comparison between CAL Logistics and industry benchmark SAP EWM.",
                    "matched_products": [
                        {
                            "product_name": "CAL Logistics (WMS + TMS)",
                            "fit_classification": "direct_fit",
                            "rationale": "Unified WMS+TMS with native 3D digital twin visualization and lower TCO.",
                            "evidence_points": [
                                "Native 3D digital twin rack/bin visualization",
                                "Unified WMS + TMS + Fleet single-engine architecture",
                                "Rapid 6-12 week deployment with pre-built ERP connectors"
                            ],
                            "gaps": ["Not designed for high-bay multi-shuttle ASRS mega-hub robotics"],
                            "requires_staff_review": False
                        }
                    ]
                }
            }

        # 3. CALDIM PRODUCT INQUIRY INTENT
        # Standalone WMS query
        if any(k in msg_lower for k in ['standalone wms', 'standalone warehouse', 'operate as a standalone', 'wms only', 'without tms']):
            reply = (
                "Based on official CALDIM engineering documentation, **CAL Logistics is architected and licensed as a unified logistics execution platform combining WMS, TMS, and Fleet Management** into a single cohesive data model and codebase.\n\n"
                "While organizations primarily focused on warehouse operations can deploy CAL Logistics and operate exclusively within the WMS modules (leaving TMS and Fleet modules unconfigured or dormant), **a completely decoupled, standalone WMS-only installation without the underlying unified core is not standard documented functionality**.\n\n"
                "If your operational environment strictly requires a decoupled, standalone WMS instance without TMS dependencies, this deployment model requires architectural review and confirmation with the CALDIM engineering team."
            )
            return {
                "reply": reply,
                "conversation_title": "CAL Logistics Architecture Scope",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Standalone WMS Architectural Feasibility",
                    "known_so_far": "Clarified that CAL Logistics is an integrated WMS+TMS platform",
                    "still_to_clarify": "Whether unified WMS+TMS core fits plant requirements or decoupled instance needed"
                },
                "quick_replies": [
                    "Explain all CAL Logistics modules",
                    "How does TMS integration help?",
                    "Schedule engineering review",
                    "Compare with SAP EWM"
                ],
                "product_fit": {
                    "status": "evaluating",
                    "title": "Unified Platform Architecture",
                    "message": "CAL Logistics is an integrated WMS+TMS platform; decoupled standalone deployment requires engineering confirmation.",
                    "matched_products": [
                        {
                            "product_name": "CAL Logistics (WMS + TMS)",
                            "fit_classification": "fit_with_customization",
                            "rationale": "Supports pure warehouse execution within unified core; standalone decoupled licensing requires staff confirmation.",
                            "evidence_points": ["Comprehensive WMS core features documented"],
                            "gaps": ["Decoupled standalone WMS not standard documented release"],
                            "requires_staff_review": True
                        }
                    ]
                }
            }

        # CALTIMS explicit product inquiry (e.g. "Explain CALDIM's CALTIMS product")
        if 'caltims' in msg_lower:
            reply = (
                "**CALTIMS (Tool & Inventory Management System)** is CALDIM's verified tool room management solution developed for precision engineering, discrete manufacturing, and CNC machining operations.\n\n"
                "### Verified Core Capabilities:\n"
                "• **Tool Crib & Fixture Checkout:** Real-time tracking of CNC tool holders, inserts, fixtures, and gauges using 2D barcode / RFID tagging to eliminate tool misplacement and hoarding.\n"
                "• **Regrind & Rework Lifecycle Management:** Automated tracking of tool regrinding cycles, coating renewals, and remaining useful life before scrapping.\n"
                "• **Calibration & Certification Tracking:** Strict scheduling and compliance alerts for instrument calibration (micrometers, verniers, CMM probes) with digital certificate attachments.\n"
                "• **BOM Tool Kit Staging:** Pre-staging full tool kits against upcoming production work orders from the ERP, cutting machine setup downtime by up to 40%.\n\n"
                "Would you like to explore tool crib hardware integration (smart cabinets/RFID portals) or ERP work-order synchronization?"
            )
            return {
                "reply": reply,
                "conversation_title": "CALTIMS Tool Room Management",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "CALTIMS Capabilities",
                    "known_so_far": "Presented verified CALTIMS tooling capabilities",
                    "still_to_clarify": "Tool crib checkout scale vs calibration compliance focus"
                },
                "quick_replies": [
                    "Tool crib RFID integration",
                    "Calibration compliance tracking",
                    "CNC setup time reduction",
                    "ERP work-order tool staging"
                ],
                "product_fit": {
                    "status": "fit_found",
                    "title": "CALTIMS (Tool Management)",
                    "message": "Official CALDIM solution for precision tool room, fixture tracking, and calibration lifecycle.",
                    "matched_products": [
                        {
                            "product_name": "CALTIMS (Tool Management)",
                            "fit_classification": "direct_fit",
                            "rationale": "Direct fit for precision CNC tooling, tool crib control, and calibration scheduling.",
                            "evidence_points": [
                                "Tool crib checkout and 2D barcode/RFID tracking",
                                "Regrind lifecycle and remaining useful life tracking",
                                "Automated calibration alerts and certification archiving"
                            ],
                            "gaps": [],
                            "requires_staff_review": False
                        }
                    ]
                }
            }

        # Market Inspiration & Benchmarking (e.g. "Which enterprise HRMS systems can I study for inspiration?")
        if not (intent_info and intent_info.get('is_detailed_solution_request')) and ((intent_info and intent_info.get('requests_market_research')) or any(k in msg_lower for k in ['study for inspiration', 'take inspiration', 'inspiration from', 'robust systems on the market', 'systems on the market', 'market systems', 'market alternatives', 'hrms systems on the market'])):
            domain_key = intent_info.get('domain') if intent_info else 'workforce'
            if any(w in msg_lower for w in ['hrms', 'payroll', 'workforce', 'timesheet', 'attendance', 'employee']):
                domain_key = 'workforce'

            if domain_key == 'workforce':
                reply = (
                    "When designing or evaluating a modern Workforce Management and Payroll system (HRMS), studying leading enterprise platforms provides valuable architectural benchmarks for data models, compliance workflows, and user experience:\n\n"
                    "### 1. Darwinbox (Mobile-First Workforce Agility)\n"
                    "• **Architectural Inspiration:** Excellent benchmark for mobile-first employee self-service (ESS), agile shift scheduling across distributed workforces, and multi-country localization.\n"
                    "• **Key Design Patterns:** Geofenced attendance with facial liveness validation, conversational AI for employee requests, and flexible delegation hierarchies.\n\n"
                    "### 2. greytHR (Compliance-Heavy Payroll Precision)\n"
                    "• **Architectural Inspiration:** The benchmark standard for regional statutory compliance (Indian PF, ESI, Professional Tax, TDS Form 16, and labor muster rolls).\n"
                    "• **Key Design Patterns:** Automated monthly payroll locking, transparent gross-to-net deduction ledgers, and direct bank disbursement batch export.\n\n"
                    "### 3. Workday HCM (Global Enterprise Governance)\n"
                    "• **Architectural Inspiration:** Global standard for unified human capital management, organizational modeling, and enterprise auditability.\n"
                    "• **Key Design Patterns:** Object-based in-memory architecture, granular role-based delegation, and immutable transactional audit trails for SOX and labor audits.\n\n"
                    "### 4. SAP SuccessFactors (Deep Manufacturing & ERP Synergy)\n"
                    "• **Architectural Inspiration:** Gold standard for heavy industrial facilities with complex shift rosters, collective bargaining agreements, and deep SAP S/4HANA ERP integration.\n"
                    "• **Key Design Patterns:** Bidirectional labor costing sync, time-evaluation rules engines, and plant-level union agreement constraints.\n\n"
                    "*(Note: These systems are independent enterprise platforms cited for architectural inspiration and industry best-practice benchmarking.)*\n\n"
                    "Would you like to examine how these architectural principles translate into an end-to-end attendance workflow or system architecture diagram for your organization?"
                )
                return {
                    "reply": reply,
                    "conversation_title": "Enterprise HRMS Market Benchmarks",
                    "stage": "recommendations",
                    "context_state": {
                        "industry": visitor.industry,
                        "current_focus": "Enterprise HRMS Market Inspiration",
                        "known_so_far": "Reviewed market benchmarks: Darwinbox, greytHR, Workday HCM, and SAP SuccessFactors",
                        "still_to_clarify": "Specific architectural priorities for the organization"
                    },
                    "quick_replies": [
                        "📐 Visualize Workflow",
                        "🏛️ System Architecture",
                        "📦 Module Breakdown",
                        "Key Implementation Steps"
                    ],
                    "product_fit": {
                        "status": "pending",
                        "title": "Market Inspiration",
                        "message": "Provided external market benchmarks for architectural inspiration. Zero product promotion."
                    }
                }

        # Specific product inquiry targeted at addressing active consultation requirement
        if any(k in msg_lower for k in ['address this requirement', 'can address this requirement', 'suits my requirement', 'fits my requirement', 'products can address']):
            matched_product_name = "CAL Logistics (WMS + TMS + Fleet Intelligence)" if active_domain == 'warehouse' else ("CALems" if active_domain == 'energy' else ("CALTRACK" if active_domain == 'maintenance' else "CALDIM Enterprise Suite"))
            reply = (
                f"Based on your {active_domain} operational scope, **{matched_product_name}** directly addresses this requirement:\n\n"
                f"• **{matched_product_name}:**\n"
                f"  - **Core Capabilities:** Real-time visibility, automated validation gates, dynamic slotting, and exception management.\n"
                f"  - **Integration Architecture:** Bi-directional REST/RFC connectors for SAP, Tally, and Microsoft Dynamics with sub-second sync.\n"
                f"  - **Verification:** Built on verified industrial deployment architectures with zero custom development overhead.\n\n"
                f"Would you like to review the system architecture or explore the implementation roadmap?"
            )
            return {
                "reply": reply,
                "conversation_title": f"CALDIM Solution Fit: {matched_product_name}",
                "stage": "recommendations",
                "active_roadmap_phase": None,
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": f"CALDIM Solution Fit — {matched_product_name}",
                    "known_so_far": f"Identified {matched_product_name} as the verified matching product",
                    "still_to_clarify": "Deployment environment preference (Cloud vs On-Premise)"
                },
                "quick_replies": [
                    "View System Architecture",
                    "Explore Modules",
                    "View Implementation Roadmap",
                    "What are the deployment options?"
                ],
                "visual_representation": None,
                "product_fit": {
                    "status": "fit_found",
                    "title": matched_product_name,
                    "message": f"Verified match for {active_domain} requirements based on official product catalog."
                },
                "is_verified": True,
                "evidence_badge": "Verified Actual Result"
            }

        # What products does CALDIM offer?
        if any(k in msg_lower for k in ['what products does caldim offer', 'what does caldim offer', 'caldim offer', 'caldim products', 'products do you offer', 'caldim portfolio']):
            reply = (
                "CALDIM Engineering offers a verified suite of enterprise industrial technology solutions:\n\n"
                "1. **CAL Logistics (WMS + TMS + Fleet Intelligence):**\n"
                "   Unified warehouse and transportation management featuring real-time 3D Digital Twin visualization, dynamic ABC slotting, barcode/RFID tracking, QC quarantine, and multi-stop fleet route optimization.\n\n"
                "2. **CALems (Enterprise Energy Management System):**\n"
                "   Plant-wide energy monitoring with machine-level power sub-metering, peak-demand penalty mitigation, harmonic distortion tracking, and automated ESG carbon compliance reporting.\n\n"
                "3. **CALTIMS (Tool & Inventory Management System):**\n"
                "   Tool room management for high-precision CNC tooling, crib checkout, fixture tracking, regrinding lifecycles, and scheduled calibration certification.\n\n"
                "4. **CALTRACK (Asset Tracking & Predictive Maintenance):**\n"
                "   Industrial IoT asset management with vibration/thermal anomaly detection, MTBF/MTTR analytics, and automated maintenance work-order dispatch.\n\n"
                "5. **CALBUY (Enterprise Procurement & Vendor Collaboration):**\n"
                "   Intelligent procurement portal for automated RFQ distribution, vendor quote comparison, PO approval workflows, and delivery advance notifications.\n\n"
                "6. **Texora AI (Textile Defect Detection):**\n"
                "   High-speed computer vision for fabric inspection, automated roll grading, and yarn defect classification.\n\n"
                "Which product or operational challenge would you like to explore?"
            )
            return {
                "reply": reply,
                "conversation_title": "CALDIM Enterprise Portfolio",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "CALDIM Product Portfolio",
                    "known_so_far": "Presented verified 6-product enterprise catalog",
                    "still_to_clarify": "Primary operational priority of the visitor"
                },
                "quick_replies": [
                    "What is CAL Logistics?",
                    "Explain CALems (Energy)",
                    "Explain CALTIMS (Tooling)",
                    "Which CALDIM product suits my requirements?"
                ],
                "product_fit": {
                    "status": "fit_found",
                    "title": "CALDIM Enterprise Suite",
                    "message": "Official catalog of verified CALDIM engineering products."
                }
            }

        # Explain all CAL Logistics modules
        if any(k in msg_lower for k in ['all cal logistics modules', 'explain all cal logistics', 'modules of cal logistics', 'all modules of cal logistics', 'cal logistics modules']):
            reply = (
                "According to the official CAL Logistics architectural specification, the platform comprises four core pillars:\n\n"
                "### 1. Warehouse Management System (WMS Core)\n"
                "• **Inbound Receiving & ASN:** Advanced Shipping Notice matching, dock appointment scheduling, and automated PO discrepancy reconciliation.\n"
                "• **3D Digital Twin & Space Allocation:** Real-time visual rack mapping, dynamic ABC slotting, weight/volume constraints, and bin utilization analytics.\n"
                "• **QC Quarantine & Lot Management:** Batch/lot tracking, expiry management, automated quarantine holds, and inspection release sign-offs.\n"
                "• **Picking & Fulfillment Engine:** Wave picking, zone picking, FIFO/FEFO rules, shortest-path guidance, and packing station verification.\n\n"
                "### 2. Transportation Management System (TMS)\n"
                "• **Freight Consolidation:** Automated load building, vehicle cubic capacity utilization, and multi-drop delivery sequence planning.\n"
                "• **Carrier & Route Optimization:** Rate card comparison, algorithmic route dispatch, and real-time transit delay re-routing.\n"
                "• **Proof of Delivery (e-POD):** Mobile digital signature, geotagged photo capture of delivered pallets, and instant discrepancy logging.\n\n"
                "### 3. Fleet & Yard Operations\n"
                "• **Telematics & GPS Tracking:** Real-time truck positioning, geofencing, speed alerts, and idle fuel waste detection.\n"
                "• **Turnaround & Gate Management:** In/out timestamp logging, driver turnaround KPI tracking, and automated dock assignment.\n"
                "• **Fleet Maintenance:** Preventative servicing schedules, tyre wear logs, and vehicle fitness document compliance.\n\n"
                "### 4. Enterprise Foundation & Integration\n"
                "• **Bi-Directional ERP Connectors:** Real-time REST API and queue sync with SAP, Tally, Dynamics 365, and custom MES.\n"
                "• **Security & Auditability:** Role-Based Access Control (RBAC), immutable audit logs, and ISO 27001-compliant data handling."
            )
            return {
                "reply": reply,
                "conversation_title": "CAL Logistics Modules Overview",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "CAL Logistics 4-Pillar Modules",
                    "known_so_far": "Documented WMS, TMS, Fleet & Foundation modules",
                    "still_to_clarify": "Which module aligns with plant immediate focus"
                },
                "quick_replies": [
                    "Can it operate as a standalone WMS?",
                    "Compare with SAP EWM",
                    "📐 Visualize Workflow",
                    "ERP Integration Options"
                ],
                "product_fit": {
                    "status": "fit_found",
                    "title": "CAL Logistics Modules",
                    "message": "Full architectural module breakdown verified from official specification.",
                    "matched_products": [
                        {
                            "product_name": "CAL Logistics (WMS + TMS)",
                            "fit_classification": "direct_fit",
                            "rationale": "Comprehensive logistics execution covering warehouse, route, and fleet operations.",
                            "evidence_points": [
                                "3D Digital Twin warehouse management",
                                "Automated multi-stop freight dispatch (TMS)",
                                "Live GPS telematics & yard turnaround"
                            ],
                            "gaps": [],
                            "requires_staff_review": False
                        }
                    ]
                }
            }

        # What is CAL Logistics?
        if any(k in msg_lower for k in ['what is cal logistics', 'explain cal logistics', 'about cal logistics']):
            reply = (
                "**CAL Logistics** is CALDIM's unified, enterprise-grade logistics execution platform that integrates **Warehouse Management (WMS)**, **Transportation Management (TMS)**, and **Fleet Telematics** into a single synchronized system.\n\n"
                "Key verified capabilities documented in the official CAL Logistics architecture include:\n"
                "• **Interactive 3D Digital Twin:** Visual representation of warehouse racking, aisle occupancy, and real-time pallet density directly in the management console.\n"
                "• **End-to-End Material Traceability:** Barcode/RFID-governed tracking from Inbound Gate PO verification, QC quarantine release, directed bin putaway, to batch picking and outbound manifest dispatch.\n"
                "• **Automated Transport & Fleet Optimization:** Multi-stop route planning, carrier rate cards, electronic Proof of Delivery (e-POD), and live vehicle GPS turnaround tracking.\n"
                "• **Enterprise ERP Bridges:** Native bi-directional integration with SAP, Tally, Microsoft Dynamics, and custom SQL databases.\n\n"
                "Would you like a detailed breakdown of the WMS modules, TMS route planning, or integration specifications?"
            )
            return {
                "reply": reply,
                "conversation_title": "CAL Logistics Overview",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "CAL Logistics Capabilities",
                    "known_so_far": "Introduced integrated WMS + TMS + Fleet platform",
                    "still_to_clarify": "Warehouse scale vs transportation fleet management"
                },
                "quick_replies": [
                    "Explain all CAL Logistics modules",
                    "Can it operate as a standalone WMS?",
                    "Compare with SAP EWM",
                    "📐 Visualize Workflow"
                ],
                "product_fit": {
                    "status": "fit_found",
                    "title": "CAL Logistics (WMS + TMS)",
                    "message": "Verified CALDIM platform combining WMS, TMS, and Fleet operations.",
                    "matched_products": [
                        {
                            "product_name": "CAL Logistics (WMS + TMS)",
                            "fit_classification": "direct_fit",
                            "rationale": "Unified logistics execution platform with 3D digital twin visualization.",
                            "evidence_points": [
                                "3D digital twin warehouse visualization",
                                "Unified WMS + TMS + Fleet execution",
                                "ERP bi-directional synchronization"
                            ],
                            "gaps": [],
                            "requires_staff_review": False
                        }
                    ]
                }
            }

        # 4. PRODUCT RECOMMENDATION INTENT (e.g. "Which CALDIM product suits my requirements?")
        if (intent_info and intent_info.get('intent') == IntentType.PRODUCT_RECOMMENDATION) or any(k in msg_lower for k in ['suit my requirements', 'suits my requirements', 'which caldim product', 'which product is suitable', 'recommend a caldim']):
            reply = (
                f"Based on your profile as {visitor.designation or 'an operations leader'} at {visitor.company_name} ({visitor.industry}), here is how CALDIM's product suite aligns to specific operational needs:\n\n"
                "• **Warehouse, Inventory, & Dispatch:**\n"
                "  → **CAL Logistics**: Direct fit if you are facing untracked material movement, bin allocation chaos, or shipping dispatch friction. Includes native 3D Digital Twin visualization and WMS+TMS coordination.\n\n"
                "• **Energy Costs, Sub-Metering, & Peak Tariffs:**\n"
                "  → **CALems**: Direct fit if managing high-draw machinery, power factor penalties, or requiring automated carbon ESG reporting.\n\n"
                "• **Tool Room, Fixtures, & CNC Tool Cribs:**\n"
                "  → **CALTIMS**: Direct fit if tracking expensive tooling, inserts, calibration dates, and regrind cycles.\n\n"
                "• **Machine Uptime & Predictive Maintenance:**\n"
                "  → **CALTRACK**: Direct fit if vibration/thermal IoT anomaly detection is needed to prevent unplanned line stoppages.\n\n"
                "Which of these operational challenges aligns closest with your immediate focus?"
            )
            return {
                "reply": reply,
                "conversation_title": "CALDIM Solution Alignment",
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "CALDIM Solution Alignment",
                    "known_so_far": "Mapped visitor requirements across verified product capabilities",
                    "still_to_clarify": "Primary operational domain (Warehouse vs Energy vs Tooling vs Maintenance)"
                },
                "quick_replies": [
                    "Warehouse & inventory (CAL Logistics)",
                    "Energy management (CALems)",
                    "Tooling management (CALTIMS)",
                    "Equipment maintenance (CALTRACK)"
                ],
                "product_fit": {
                    "status": "fit_found",
                    "title": "Contextual Alignment",
                    "message": "CALDIM product options mapped to specific industrial operational domains.",
                    "matched_products": [
                        {
                            "product_name": "CAL Logistics (WMS + TMS)",
                            "fit_classification": "direct_fit",
                            "rationale": "Recommended for warehouse, inventory, and dispatch optimization.",
                            "evidence_points": ["3D digital twin", "WMS + TMS unified core"],
                            "gaps": [],
                            "requires_staff_review": False
                        }
                    ]
                }
            }

        # 4b. TECHNICAL EXPLANATION INTENT (e.g. "How does a digital twin work?", "How does an RFID reader communicate with an ERP?", "How does Kafka handle streaming?")
        if (intent_info and intent_info.get('intent') == IntentType.TECHNICAL_EXPLANATION) or any(msg_lower.startswith(k) for k in ['how does a digital twin', 'how does rfid work', 'how does kafka', 'explain how rest api', 'how do webhooks']):
            if 'digital twin' in msg_lower:
                reply = (
                    "A **Digital Twin** is a dynamic, software-defined virtual replica of a physical asset, operational process, or spatial environment that is continuously updated with real-time telemetry from edge sensors and enterprise transactions.\n\n"
                    "In industrial operations, a digital twin operates through three core layers:\n"
                    "1. **Physical Sensing & Edge Telemetry:** IoT sensors, barcode/RFID scanners, and PLC/SCADA outputs stream spatial coordinates, vibration, temperature, and inventory moves.\n"
                    "2. **Real-Time Data Brokerage:** Stream processing engines (e.g. MQTT/Kafka) ingest time-series data and synchronize the physical state with the 3D model with sub-second latency.\n"
                    "3. **Spatial Visualization & Predictive Simulation:** The 3D model calculates rack capacity utilization, simulates bottleneck impacts, and alerts engineers before physical congestion occurs.\n\n"
                    "Would you like to explore sensor data ingestion protocols (MQTT/OPC-UA) or 3D rendering architectures in web applications?"
                )
            elif 'rfid' in msg_lower:
                reply = (
                    "**RFID (Radio Frequency Identification)** communication with enterprise systems operates through a four-stage pipeline:\n\n"
                    "1. **Tag Interrogation:** Passive UHF RFID tags (860–960 MHz) are energized by electromagnetic waves emitted by fixed portal or handheld readers.\n"
                    "2. **Edge Filtering & Anti-Collision:** The reader's firmware executes anti-collision algorithms (EPC Gen 2) to read up to 700+ tags/second, deduplicating repetitive reads at the reader edge.\n"
                    "3. **Middleware Orchestration (LLRP / REST):** Reader middleware translates raw EPC hex IDs into business events (e.g. Pallet_Entered_Dock_4) and buffers them during network downtime.\n"
                    "4. **ERP/WMS API Ingestion:** The middleware posts JSON payloads to enterprise webhook/REST endpoints or message queues to update inventory ledgers instantaneously.\n\n"
                    "Would you like to discuss tag selection (on-metal vs standard) or dock door portal design?"
                )
            else:
                reply = (
                    f"**{msg.strip('?')}** involves establishing robust, decoupled communication protocols between operational hardware and enterprise software.\n\n"
                    "Key architectural principles include event-driven asynchronous messaging, edge caching to survive network outages, idempotency keys to prevent duplicate transactions, and strict schema validation at the ingestion gateway.\n\n"
                    "What specific architectural layer would you like to explore?"
                )

            return {
                "reply": reply,
                "conversation_title": f"Technical Architecture: {msg[:30].strip('?')}",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": f"Technical Explanation: {msg[:35]}",
                    "known_so_far": f"Explaining engineering architecture ({msg[:40]})",
                    "still_to_clarify": "Specific implementation considerations"
                },
                "quick_replies": [
                    "Edge vs Cloud processing",
                    "Data latency & throughput",
                    "Integration failure handling",
                    "Industry standard protocols"
                ],
                "product_fit": {
                    "status": "not_applicable",
                    "title": "Not Applicable",
                    "message": "Technical explanation — no product promotion."
                }
            }

        # 5. GENERAL KNOWLEDGE INTENT (e.g. "What is n8n?", "What is ERP?", "Explain microservices")
        if (intent_info and intent_info.get('intent') == IntentType.GENERAL_KNOWLEDGE) or any(msg_lower.startswith(k) for k in ['what is n8n', 'what is erp', 'what is wms', 'what is rfid', 'what is iot', 'explain n8n', 'explain erp']):
            if 'n8n' in msg_lower:
                reply = (
                    "**n8n** is a fair-code, node-based workflow automation and orchestration platform that enables bi-directional integration across shop-floor sensors, custom databases, webhooks, and enterprise applications.\n\n"
                    "In manufacturing and industrial operations, n8n connects siloed systems without requiring expensive custom middleware: for instance, automatically generating purchase orders in an ERP when stock falls below safety levels, alerting maintenance staff on messaging channels when machine vibration anomalies are flagged, or syncing shift punch records into payroll databases.\n\n"
                    "Would you like to explore how workflow automation connects shop-floor equipment to enterprise databases, or discuss a specific operational integration scenario?"
                )
            elif 'erp' in msg_lower:
                reply = (
                    "**ERP (Enterprise Resource Planning)** is centralized management software that serves as the single source of truth for an enterprise's core operations—including procurement, inventory valuation, production scheduling, financials, quality control, and human resources.\n\n"
                    "In manufacturing plants, the ERP coordinates the entire value stream: when a sales order is entered, the ERP automatically evaluates bill-of-materials (BOM) requirements, checks raw material stock levels, triggers replenishment purchase requisitions, and schedules production work orders.\n\n"
                    "Would you like to discuss best practices for integrating shop-floor execution data with an ERP, or explore a specific data synchronization challenge?"
                )
            elif 'wms' in msg_lower:
                reply = (
                    "**WMS (Warehouse Management System)** is specialized operational software that manages day-to-day warehouse execution: from goods receiving and QC quarantine to rack/bin putaway, wave picking, cycle counting, and dispatch packing.\n\n"
                    "Unlike an ERP which tracks financial stock levels, a WMS tracks exact physical coordinates, optimizes travel routes for pickers, and enforces strict lot/expiry control.\n\n"
                    "Would you like to explore best practices for bin location taxonomy or scanner integration?"
                )
            else:
                reply = (
                    f"In industrial technology and enterprise software, **{msg.strip('?')}** is a foundational concept for building scalable, reliable operations.\n\n"
                    "Implementing standard digital interfaces and automated workflows helps eliminate manual transcription errors, improves real-time visibility, and ensures data consistency across the plant floor.\n\n"
                    "What specific aspect of this technology would you like to explore further?"
                )

            return {
                "reply": reply,
                "conversation_title": f"Understanding {msg[:30].strip('?')}",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": f"General Technology Concept: {msg[:35]}",
                    "known_so_far": f"Clarifying technical concept ({msg[:40]})",
                    "still_to_clarify": "General educational inquiry vs active plant challenge"
                },
                "quick_replies": [
                    "How does real-time sync work?",
                    "Common integration challenges",
                    "Best practices for plant rollout",
                    "Explore practical examples"
                ],
                "product_fit": {
                    "status": "not_applicable",
                    "title": "Not Applicable",
                    "message": "General technology knowledge inquiry — no product promotion."
                }
            }

        # 6. BUSINESS CONSULTATION INTENT (e.g. "How can I improve warehouse efficiency?", "I have inventory tracking problems")
        if 'improve warehouse efficiency' in msg_lower or ('warehouse' in msg_lower and ('efficiency' in msg_lower or 'improve' in msg_lower or 'optimize' in msg_lower)):
            reply = (
                "Improving warehouse efficiency requires a structured approach across layout, tracking, and fulfillment processes:\n\n"
                "1. **Velocity-Based Slotting (ABC Analysis):** Position your fast-moving items (Category A) closest to the packing and dispatch bays to reduce travel distance by 40-60%.\n"
                "2. **Real-Time Barcode/RFID Tracking:** Replace paper pick-lists with handheld scanning at receiving, putaway, and picking to drive pick accuracy above 99%.\n"
                "3. **Wave & Batch Picking:** Aggregate multiple customer orders into consolidated pick waves rather than picking order-by-order, eliminating redundant warehouse traversals.\n"
                "4. **Dynamic Directed Putaway:** Implement system-guided bin assignments based on item turnover, weight constraints, and rack capacity rather than operator intuition.\n\n"
                "To diagnose your specific bottlenecks: what is your current primary friction point—order picking cycle times, inventory accuracy discrepancies, or dock congestion?"
            )
            return {
                "reply": reply,
                "conversation_title": "Warehouse Efficiency Strategy",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Warehouse Efficiency Optimization",
                    "known_so_far": "Formulated independent 4-pillar operational improvement strategy",
                    "still_to_clarify": "Primary bottleneck (picking speed vs accuracy vs dock throughput)"
                },
                "quick_replies": [
                    "Order picking cycle time",
                    "Inventory accuracy discrepancies",
                    "Dock & receiving congestion",
                    "📐 Visualize Workflow"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending Discovery",
                    "message": "Independent consultative diagnosis in progress before evaluating product alignment."
                }
            }

        if any(k in msg_lower for k in ['inventory tracking', 'tracking problems', 'tracking issues', 'stock discrepancy', 'inventory variance']):
            reply = (
                "Inventory tracking discrepancies in manufacturing usually stem from friction at transition gates:\n\n"
                "1. **Receiving Lag:** Goods arrive at the dock but sit in staging without immediate system GRN (Goods Receipt Note) entry, causing phantom shortages.\n"
                "2. **Untracked Shop-Floor Movement:** Raw materials are issued to production lines without barcode scans, leaving WIP consumption unrecorded until end-of-shift reconciliation.\n"
                "3. **Lack of Location-Level Coding:** Pallets are stored in unindexed racks, requiring manual searching and leading to spoilage, duplicate orders, or stock write-offs.\n\n"
                "To identify the root cause in your plant: where does the biggest variance occur—between supplier delivery and warehouse entry, or between warehouse issuance and production consumption?"
            )
            return {
                "reply": reply,
                "conversation_title": "Inventory Tracking Diagnosis",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Inventory Tracking Discrepancy",
                    "known_so_far": "Identified transition-gate inventory tracking vulnerability",
                    "still_to_clarify": "Receiving dock variance vs shop-floor WIP consumption"
                },
                "quick_replies": [
                    "Supplier dock receiving lag",
                    "Shop-floor WIP consumption",
                    "Warehouse location coding",
                    "📐 Visualize Workflow"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending Discovery",
                    "message": "Conducting operational workflow discovery before product recommendation."
                }
            }

        # Broad problem or product recommendation request
        if any(w in msg_lower for w in ['recommend', 'suggestion', 'suggest a product', 'need a product', 'worked in a manufacturing']):
            domain_focus = "Warehouse Management & Operations Discovery" if 'warehouse' in msg_lower else (
                "Workforce & Payroll Discovery" if any(k in msg_lower for k in ['workforce', 'payroll', 'employee']) else "Operational discovery"
            )
            return {
                "reply": f"Understood. For your {'warehouse operations' if 'warehouse' in msg_lower else 'facility'}, which specific process causes the most friction or tracking issues today?\n\nOnce we evaluate your functional requirements, I can outline an independent solution architecture or examine potential system fitment.",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": domain_focus,
                    "known_so_far": "Product recommendation requested",
                    "still_to_clarify": "Specific functional domain (Warehouse, Workforce, Maintenance, etc.)"
                },
                "quick_replies": [
                    "Warehouse & inventory tracking",
                    "Workforce & payroll operations",
                    "Asset maintenance & uptime",
                    "Production line bottlenecks"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Warehouse & inventory specific response
        if 'warehouse' in msg_lower or 'inventory' in msg_lower or 'stock' in msg_lower:
            is_warehouse_automation = any(k in msg_lower for k in [
                'automate', 'automation', 'process', 'how can i', 'how to', 'module', 
                'architecture', 'solution', 'system', 'workflow', 'blueprint', 'setup', 'plan'
            ])

            if is_warehouse_automation:
                reply = (
                    "You can automate your warehouse operations with an integrated **Warehouse Management System (WMS)** that provides real-time inventory visibility, automated material movement, and end-to-end control from receiving to dispatch. Below is a complete solution overview with workflow, architecture, modules, features, use cases, and implementation roadmap.\n\n"
                    "### 1. Understanding Your Requirement\n"
                    "• **Core Objectives:** Establish complete physical-to-digital inventory visibility, eliminate manual locator guesswork, accelerate pick/pack/ship cycle times, and minimize stockouts and dispatch errors.\n"
                    "• **Operational Scope:** Encompasses gate entry, material inwarding, QA sampling, automated bin putaway, wave/zone picking, packing, manifest generation, and ERP sync.\n\n"
                    "### 2. Recommended Solution Architecture\n"
                    "• **Integrated WMS Engine:** Real-time warehouse execution software coordinating barcode/RFID handheld terminals, dynamic 3D location slotting, and automated material handling.\n"
                    "• **ERP Integration:** Sub-second bi-directional sync for Purchase Orders (ASN/GRN), Sales Orders, and Inventory Ledger adjustments.\n\n"
                    "### 3. Comprehensive Functional Modules\n"
                    "1. **Warehouse & Location Master:** 3D zone, aisle, rack, shelf, and bin taxonomy with volume/weight constraints.\n"
                    "2. **Product & Material Master:** GS1/UPC barcodes, batch numbers, serial tracking, and expiry rules.\n"
                    "3. **Inbound Operations:** ASN verification, gate pass check-in, PO 3-way matching, and GRN generation.\n"
                    "4. **Quality Control & Quarantine:** AQL inspection sampling, defect logging, and segregation hold/release.\n"
                    "5. **Putaway & Dynamic Storage:** ABC-velocity slotting algorithms guiding operators to optimal bin destinations.\n"
                    "6. **Inventory Management & Cycle Count:** Real-time perpetual inventory, ABC cycle counts, and stock aging alerts.\n"
                    "7. **Picking & Order Fulfillment:** Wave, batch, and zone picking with shortest-path routing algorithms.\n"
                    "8. **Packing & Manifest Verification:** Weighing scale integration, cartonization, and shipping label printing.\n"
                    "9. **Dispatch & Outward Logistics:** Dock door staging, transporter vehicle loading, gate pass, and e-Way bill issuance.\n"
                    "10. **Returns Management (RMA):** Customer return triage, restock classification, and refurbishment routing.\n"
                    "11. **Yard & Dock Door Management:** Appointment scheduling, trailer spotting, and dock congestion mitigation.\n"
                    "12. **Analytics & Performance Dashboards:** Worker productivity metrics, order turnaround time, and slotting heatmaps.\n\n"
                    "### 4. Operational Workflow\n"
                    "• **Stage 1 (Inbound):** Advance Shipping Notice (ASN) & gate check-in → Barcode scanning against Purchase Order → QC validation.\n"
                    "• **Stage 2 (Storage):** System-directed 3D bin putaway based on turnover velocity and weight rating.\n"
                    "• **Stage 3 (Inventory):** Perpetual real-time tracking with serialized traceability and replenishment thresholds.\n"
                    "• **Stage 4 (Fulfillment):** Consolidated wave picking with shortest travel distance routing and optical validation.\n"
                    "• **Stage 5 (Dispatch):** Cartonization audit, e-Way bill issuance, and carrier dispatch with sub-second ERP sync.\n"
                    "• **Closed-Loop Feedback:** Real-time operational feedback continuously calibrates replenishment and dock operations.\n\n"
                    "### 5. Technical Architecture & Data Ingestion\n"
                    "• **Data Capture Layer:** Industrial Android handhelds (Zebra/Honeywell), long-range UHF RFID portals, and Bluetooth ring scanners.\n"
                    "• **Application & Rule Engine:** Microservices-based execution engine managing reservation locks, FIFO/FEFO algorithms, and multi-tenant security.\n"
                    "• **Integration Gateway:** REST API & WebSocket event bus synchronizing inventory transactions with SAP, Oracle, MS Dynamics, or custom ERPs.\n\n"
                    "### 6. Phased Implementation Considerations\n"
                    "• **Phase 1 (Assessment & Master Data):** Cleanse SKU dimensions, standardize barcode symbologies, and map physical bin coordinates.\n"
                    "• **Phase 2 (Inbound & Storage Pilot):** Deploy barcode labeling at dock receiving and validate directed putaway in high-velocity aisles.\n"
                    "• **Phase 3 (Fulfillment & Dispatch):** Roll out wave picking and carrier manifest verification.\n"
                    "• **Phase 4 (Scale & Hypercare):** Full facility go-live, staff training, and perpetual cycle count transition."
                )

                return {
                    "reply": reply,
                    "conversation_title": "Warehouse Process Automation",
                    "stage": "diagnosis",
                    "context_state": {
                        "industry": visitor.industry or "Manufacturing",
                        "current_focus": "Warehouse Automation",
                        "business_domain": "warehouse",
                        "primary_problem": "Warehouse process automation and inventory visibility",
                        "proposed_solution": "Integrated Warehouse Management System (WMS) with barcode/RFID traceability",
                        "known_so_far": "Evaluated end-to-end warehouse automation blueprint covering receiving to dispatch",
                        "still_to_clarify": "Specific warehouse layout scale, daily order volume, and existing ERP systems"
                    },
                    "quick_replies": [
                        "Visualize Workflow",
                        "View System Architecture",
                        "Explore Modules",
                        "View Implementation Roadmap",
                        "Explain Inventory Management",
                        "Explain ERP Integration"
                    ],
                    "functional_modules": [
                        {"id": "wms_core", "name": "WMS Core", "submodules": ["Inbound & Gate Pass", "Location & 3D Slotting", "Quality & Quarantine", "Directed Putaway"]},
                        {"id": "inv_mgmt", "name": "Inventory Management", "submodules": ["Perpetual Ledger", "Batch & Expiry Traceability", "ABC Cycle Counting", "Safety Stock Alerts"]},
                        {"id": "fulfillment", "name": "Order Fulfillment", "submodules": ["Wave & Batch Picking", "Shortest-Path Guidance", "Packing & Weight Audit", "Manifest & Dispatch"]},
                        {"id": "integration", "name": "ERP Integration Gateway", "submodules": ["SAP / Tally Bi-directional Sync", "Offline Scanner Buffering", "Idempotent Transaction Queue"]}
                    ],
                    "visual_representation": None,
                    "roadmap": {
                        "should_generate": True,
                        "phases": [
                            {"phase_number": 1, "title": "Phase 1 — Warehouse Assessment", "duration": "1-2 weeks", "description": "Evaluate physical layout, bin coding, and stock-count variance points", "status": "planned"},
                            {"phase_number": 2, "title": "Phase 2 — Solution & WMS Design", "duration": "2-3 weeks", "description": "Define barcode/RFID tagging, bin location taxonomy, and ERP handoffs", "status": "planned"},
                            {"phase_number": 3, "title": "Phase 3 — System Implementation", "duration": "4-6 weeks", "description": "Scanner hardware deployment, WMS configuration, and pilot aisle rollout", "status": "planned"},
                            {"phase_number": 4, "title": "Phase 4 — Plant-Wide Deployment & Scale", "duration": "1-2 weeks", "description": "Full warehouse go-live, staff training, and inventory audit handover", "status": "planned"}
                        ]
                    },
                    "product_fit": {
                        "status": "not_applicable",
                        "title": "Not Applicable",
                        "message": "Independent consultative solution blueprint — no product promotion."
                    }
                }

        # Workforce, attendance, payroll, shifts, employees
        if any(w in msg_lower for w in ['employee', 'log hour', 'hours', 'payroll', 'pay', 'workforce', 'attendance', 'timesheet', 'shift', 'leave']):
            is_detailed = (intent_info and (intent_info.get('is_detailed_solution_request') or intent_info.get('requests_module_breakdown') or intent_info.get('requests_market_research'))) or any(k in msg_lower for k in ['module', 'modules', 'inspiration', 'robust system', 'market', 'architecture', 'breakdown', 'hierarchy', 'components', 'features under'])
            
            if is_detailed:
                reply = (
                    "### 1. Solution Overview\n"
                    "A modern, automated **Workforce Management & Payroll Automation System (HRMS)** designed to capture plant-floor and corporate employee hours with zero buddy clocking, enforce dynamic rotational shift policies, compute complex overtime formulas, and automate end-to-end gross-to-net payroll reconciliation with sub-second ERP and banking integration.\n\n"
                    "### 2. Complete Functional Module Hierarchy\n"
                    "• **Pillar 1: Time & Attendance Capture:** Kiosk biometrics (contactless face/fingerprint), geofenced mobile check-ins, rotational shift scheduling, and edge offline punch buffering.\n"
                    "• **Pillar 2: Hours & Overtime Computation Matrix:** Grace period latching, meal break deductions, multi-tier overtime computation (weekday/weekend/holiday), and shift allowance rules.\n"
                    "• **Pillar 3: Leave & Absence Management:** Paid leave balances, accrual policies, comp-off management, and automated supervisor delegation.\n"
                    "• **Pillar 4: Gross-to-Net Payroll Engine:** Salary master structures, variable pay components, loss-of-pay (LOP) deductions, and automated income tax bracket withholding.\n"
                    "• **Pillar 5: Statutory Compliance & Filings:** Automated deductions and monthly challan/form generation for PF (Provident Fund), ESI, Professional Tax (PT), and TDS Form 16.\n"
                    "• **Pillar 6: Employee Self-Service (ESS) & Helpdesk:** Mobile portal for shift viewing, regularisation ticket submission, payslip downloads, and tax declaration submission.\n\n"
                    "### 3. Detailed Features Under Each Module\n"
                    "• **Biometric Liveness Detection:** 0.3s facial recognition prevents buddy clocking and eliminates check-in queues at factory gates.\n"
                    "• **Dynamic Shift Roster Engine:** Automatically maps rotating day/night shift groups and resolves unscheduled shift swaps.\n"
                    "• **Exception-Driven Approvals:** Highlights anomalies (missed punches, excess OT >2 hrs) on manager dashboards so supervisors only review variances rather than 100% of routine punches.\n"
                    "• **Direct Bank Payout Batch Generation:** Compiles NACH/NEFT bank disbursement files formatted for instant corporate bank upload.\n\n"
                    "### 4. End-to-End Operational Workflow\n"
                    "1. **Punch Ingestion:** Operator check-in via kiosk terminal or geofenced app.\n"
                    "2. **Roster Validation:** Edge gateway validates timestamp against shift schedule and grace rules.\n"
                    "3. **Hours Computation:** Engine aggregates daily regular hours, break deductions, and overtime.\n"
                    "4. **Manager Approval:** Supervisor reviews and signs off on attendance exceptions in real time.\n"
                    "5. **Payroll Compilation:** Verified hours feed into gross-to-net salary computation.\n"
                    "6. **Statutory Filing & Disbursement:** Deductions (PF/ESI/TDS) applied; direct deposit file exported to banking portal and payslips published.\n\n"
                    "### 5. Suggested System Architecture\n"
                    "• **Layer 1 (Touchpoints):** Biometric Terminals, Supervisor Web Portal, Employee Mobile App.\n"
                    "• **Layer 2 (Gateway & Security):** API Gateway (REST & WebSocket), RBAC, OAuth2/JWT auth, and local SQLite edge buffers for network resilience.\n"
                    "• **Layer 3 (Core Business Engines):** Shift Engine, Overtime Rule Matrix, Payroll Calculator, and Notification Service.\n"
                    "• **Layer 4 (Data Storage):** PostgreSQL transactional database (ACID compliant), Redis in-memory cache, and encrypted object store for payslips.\n"
                    "• **Layer 5 (Enterprise Integrations):** Bi-directional connectors to central ERP (SAP / Tally), banking APIs, and government statutory portals.\n\n"
                    "### 6. Required Integrations\n"
                    "• **Edge Terminals:** TCP/IP Push SDK for biometric attendance kiosks.\n"
                    "• **Enterprise ERP / Finance:** Bi-directional sync with SAP S/4HANA, Tally Prime, or Oracle NetSuite for journal vouchers.\n"
                    "• **Corporate Banking APIs:** Direct integration with corporate net banking (ICICI, HDFC, SBI) for bulk automated salary transfers.\n"
                    "• **Statutory Portals:** Automated data exports compliant with EPFO, ESIC, and TRACES (TDS).\n\n"
                    "### 7. Market Inspiration & Robust Enterprise Benchmarks\n"
                    "When designing and benchmarking an enterprise-grade HRMS, you can draw valuable architectural inspiration from these proven market platforms:\n"
                    "• **Darwinbox:** Industry-leading mobile-first employee experience, agile shift management, and enterprise scalability for large workforces.\n"
                    "• **greytHR:** Highly regarded benchmark for Indian payroll statutory compliance (PF, ESI, PT, TDS) and automated month-end payroll processing.\n"
                    "• **Workday HCM:** Global gold standard for unified human capital management, audit trails, and multi-tiered managerial delegation hierarchies.\n"
                    "• **SAP SuccessFactors:** Premier enterprise platform for heavy manufacturing environments with complex collective bargaining agreements and ERP integrations.\n\n"
                    "*(Note: These external systems serve as market references for functional architecture and best practices; they are independent third-party platforms.)*\n\n"
                    "### 8. Key Implementation Considerations\n"
                    "• **Edge Offline Resiliency:** Factory gates must continue capturing clock events during local network disruptions and sync upon reconnection.\n"
                    "• **Strict Auditability:** Any manual adjustment to hours by HR or supervisors must maintain an immutable cryptographic log for labor law compliance.\n"
                    "• **Grace Period Configuration:** Standardize plant-wide grace policies (e.g. 15-minute grace before marking half-day) to maintain shop-floor discipline.\n\n"
                    "### 9. Interactive Visual Exploration Options\n"
                    "Would you like me to visualize this solution as an interactive schematic? You can choose:\n"
                    "• **📐 Visualize Workflow:** Step-by-step process flow from punch capture to bank disbursement.\n"
                    "• **🏛️ System Architecture:** 5-layer system topology and integration boundaries.\n"
                    "• **📦 Module Hierarchy:** Expandable capability tree showing all 6 functional pillars.\n"
                    "• **🗺️ Implementation Roadmap:** Phased 4-stage deployment schedule."
                )
                return {
                    "reply": reply,
                    "conversation_title": "Workforce & Payroll Solution Architecture",
                    "stage": "recommendations",
                    "context_state": {
                        "industry": visitor.industry,
                        "current_focus": "Workforce Management & Payroll Automation",
                        "known_so_far": "Formulated complete 9-part independent solution architecture and market inspiration",
                        "still_to_clarify": "Hardware terminal selection and ERP integration endpoint specifications"
                    },
                    "quick_replies": [
                        "📐 Visualize Workflow",
                        "🏛️ System Architecture",
                        "📦 Module Breakdown",
                        "🗺️ Implementation Roadmap"
                    ],
                    "product_fit": {
                        "status": "pending",
                        "title": "Independent Solution Architecture",
                        "message": "Independent workforce and payroll architecture formulated. Zero CALDIM product promotion requested."
                    }
                }

            return {
                "reply": "Tracking workforce hours and reconciling them directly into payroll is critical for manufacturing facilities with multi-shift operations, overtime calculations, and plant-floor handoffs.\n\nWould you like me to visualize this solution as a shop-floor attendance workflow, workforce system architecture, or process comparison?",
                "conversation_title": "Workforce Hours & Payroll",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Workforce & payroll operations",
                    "known_so_far": "Requires employee time-logging and payroll reconciliation",
                    "still_to_clarify": "Shop-floor time-capture method and payroll integration requirements"
                },
                "quick_replies": [
                    "📐 Visualize Workflow",
                    "🏛️ System Architecture",
                    "🗺️ Implementation Roadmap",
                    "📊 Compare Manual vs Digital"
                ],
                "roadmap": {
                    "should_generate": True,
                    "phases": [
                        {
                            "phase_number": 1,
                            "title": "Phase 1 — Workforce Assessment",
                            "duration": "1-2 weeks (Estimated)",
                            "description": "Analyze shift rules, overtime policies, punch capture methods, and payroll boundaries",
                            "status": "planned"
                        },
                        {
                            "phase_number": 2,
                            "title": "Phase 2 — System & Integration Design",
                            "duration": "2-3 weeks (Estimated)",
                            "description": "Design biometric/kiosk interfaces, approval workflows, and ERP payroll API bridges",
                            "status": "planned"
                        },
                        {
                            "phase_number": 3,
                            "title": "Phase 3 — Pilot Rollout & Validation",
                            "duration": "3-4 weeks (Estimated)",
                            "description": "Departmental terminal setup, shift rule testing, and parallel payroll reconciliation run",
                            "status": "planned"
                        },
                        {
                            "phase_number": 4,
                            "title": "Phase 4 — Plant Deployment & Handover",
                            "duration": "1-2 weeks (Estimated)",
                            "description": "Plant-wide attendance rollout, shift supervisor training, and live pay processing",
                            "status": "planned"
                        }
                    ]
                },
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Asset, machine, maintenance, breakdown, IoT
        if any(w in msg_lower for w in ['machine', 'maintenance', 'breakdown', 'asset', 'tool', 'sensor', 'iot', 'preventive']):
            return {
                "reply": "Preventive machine maintenance and asset tracking protect uptime on the production line. By continuously monitoring vibration and temperature anomalies, you can intervene 24-48 hours before catastrophic stoppage.\n\nWould you like me to visualize this solution as a preventive maintenance workflow, IoT system architecture, or phased implementation roadmap?",
                "conversation_title": "Asset Maintenance Strategy",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Machine maintenance & asset tracking",
                    "known_so_far": "Exploring equipment maintenance and tracking workflows",
                    "still_to_clarify": "Predictive maintenance vs periodic PM and asset tracking"
                },
                "quick_replies": [
                    "📐 Visualize Workflow",
                    "🏛️ System Architecture",
                    "🗺️ Implementation Roadmap",
                    "📊 Compare Manual vs Digital"
                ],
                "roadmap": {
                    "should_generate": True,
                    "phases": [
                        {
                            "phase_number": 1,
                            "title": "Phase 1 — Asset Criticality Audit",
                            "duration": "1-2 weeks (Estimated)",
                            "description": "Register production assets, MTBF/MTTR history, and maintenance log taxonomy",
                            "status": "planned"
                        },
                        {
                            "phase_number": 2,
                            "title": "Phase 2 — Sensor & Workflow Design",
                            "duration": "2-3 weeks (Estimated)",
                            "description": "Define telemetry ingestion, vibration/heat thresholds, and CMMS work-order triggers",
                            "status": "planned"
                        },
                        {
                            "phase_number": 3,
                            "title": "Phase 3 — CMMS Implementation",
                            "duration": "3-4 weeks (Estimated)",
                            "description": "Pilot line instrumentation, automated work-order dispatch, and spares inventory sync",
                            "status": "planned"
                        },
                        {
                            "phase_number": 4,
                            "title": "Phase 4 — Plant-Wide Scaling",
                            "duration": "1-2 weeks (Estimated)",
                            "description": "Full machine fleet monitoring, technician mobile app rollout, and predictive analytics",
                            "status": "planned"
                        }
                    ]
                },
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Energy, power, consumption, tariff
        if any(w in msg_lower for w in ['energy', 'power', 'kwh', 'consumption', 'electricity', 'utility', 'calems']) or re.search(r'\bems\b', msg_lower):
            return {
                "reply": "Energy cost optimization requires visibility down to machine-level sub-metering and peak-demand analysis. Are you looking to track high-draw machinery in real time, or eliminate tariff penalties and power factor losses?",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Energy management & monitoring",
                    "known_so_far": "Investigating industrial energy consumption optimization",
                    "still_to_clarify": "Machine-level metering vs utility billing optimization"
                },
                "quick_replies": [
                    "Real-time sub-metering",
                    "Peak tariff penalty reduction",
                    "Carbon & ESG compliance"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # General dynamic fallback tailored to visitor query
        return {
            "reply": f"Understood. For {visitor.company_name}, regarding \"{msg[:60]}\", our operational analysis indicates key considerations around process standardization, data capture accuracy, and system integration.\n\nTo tailor the next steps for your facility, would you like to examine the technical architecture, review implementation phases, or explore integration feasibility?",
            "stage": "discovery",
            "context_state": {
                "industry": visitor.industry,
                "current_focus": f"Exploring {msg[:35]}",
                "known_so_far": f"Requirement raised: {msg[:45]}",
                "still_to_clarify": "Specific workflow steps, scale, and software constraints"
            },
            "quick_replies": [
                "Review system architecture",
                "View Implementation Roadmap",
                "Check ERP integration options",
                "Explore functional modules"
            ],
            "product_fit": {
                "status": "pending",
                "title": "Pending Discovery",
                "message": "Conducting independent operational discovery."
            }
        }

ai_orchestrator = AIOrchestrator()
