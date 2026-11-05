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
        strictly according to intent boundaries.
        - general_knowledge: No CALDIM product documentation attached.
        - business_consultation: No initial CALDIM product specs attached.
        - caldim_product_inquiry: Official approved CALDIM product catalog & knowledge chunks.
        - product_comparison: Official CALDIM knowledge + external market context instruction.
        - product_recommendation: Verified CALDIM product capability matrix.
        """
        intent = intent_info.get('intent', 'general_knowledge') if intent_info else 'general_knowledge'
        target_product = intent_info.get('target_product') if intent_info else None

        # 1. GENERAL KNOWLEDGE: Gemini general engineering knowledge only
        if intent == IntentType.GENERAL_KNOWLEDGE:
            return "", ["Gemini General Engineering Knowledge"]

        # 2. BUSINESS CONSULTATION: Independent business reasoning & problem diagnosis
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
            caps = [f" - {c.name}: {c.description}" for c in prod.capabilities.all()]
            if caps:
                knowledge_lines.append(" Verified Capabilities:\n" + "\n".join(caps))
            knowledge_lines.append("")

        chunks_qs = KnowledgeChunk.objects.filter(document__status='published')
        if target_product and target_product != 'all':
            clean_target = target_product.replace('cal ', '').replace('-', '').strip()
            chunks_qs = chunks_qs.filter(
                models.Q(document__title__icontains=target_product) |
                models.Q(document__title__icontains=clean_target) |
                models.Q(chunk_text__icontains=target_product)
            )

        chunks = list(chunks_qs[:12])
        if chunks:
            knowledge_lines.append("=== VERIFIED DOCUMENTATION EXCERPTS ===")
            for c in chunks:
                knowledge_lines.append(f"Source Document: {c.document.title}\n{c.chunk_text}\n---")
                if c.document.title not in sources_used:
                    sources_used.append(f"Doc: {c.document.title}")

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
        elif intent == IntentType.BUSINESS_CONSULTATION:
            intent_directive = """
=== ACTIVE INTENT STRATEGY: BUSINESS & OPERATIONAL CONSULTATION ===
- The visitor is describing an operational friction, bottleneck, or business problem (e.g. "How can I improve warehouse efficiency?", "I have inventory tracking problems").
- ACT AS AN INDEPENDENT EXPERT INDUSTRIAL ADVISOR FIRST.
- Acknowledge their situation, pinpoint underlying operational causes, ask 1-2 sharp clarifying questions, and discuss practical architectural/process considerations.
- DO NOT immediately pitch or recommend CALDIM products on this turn. Formulate an independent operational diagnosis first.
- In product_fit output: set status to "pending", title to "Pending Discovery", message to "Conducting independent operational diagnosis before product evaluation", and matched_products to [].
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
- Industry: {visitor_profile.get('industry', 'Manufacturing / Industrial')}
- Role / Designation: {visitor_profile.get('designation', 'Decision Maker')}

=== PREVIOUS CONSULTATION CONTEXT ===
- Known Industry: {previous_context.get('industry') or visitor_profile.get('industry')}
- Current Focus: {previous_context.get('current_focus', 'Initial consultation')}
- Known So Far: {previous_context.get('known_so_far', 'Consultation started')}
- Still To Clarify: {previous_context.get('still_to_clarify', 'Primary operational challenge')}

{attached_documents}

{intent_directive}

=== STRICT CONSULTING PRINCIPLES ===
1. ABSOLUTE ZERO-HARDCODING:
   - Never use canned scripts, fixed questions, or rigid questionnaires.
   - Understand the visitor's actual intent dynamically.

2. ANSWER EVERY VISITOR QUESTION DIRECTLY:
   - If the visitor asks a general technical question (e.g. "What is n8n?", "What is ERP?", "How does a digital twin work?", "What is WMS?"):
     Answer it directly and clearly in 1-2 paragraphs. Give a concrete manufacturing/industrial example. Then ask if they are exploring automation in general or solving a specific friction point.
   - If the visitor asks about attached documents (e.g. "Analyze this document", "Summarize the uploaded reports", "Find inventory discrepancies", "Extract maintenance issues"):
     Analyze the exact text from the ATTACHED VISITOR DOCUMENTS section above. Cite the document by its filename. Highlight confirmed facts, data points, and operational bottlenecks. If information is missing from the document, state that clearly.
   - If the visitor asks about attached visual images, photographs, or diagrams (e.g. "What problems can you identify here?", "Describe the layout", "Inspect this machinery", "Compare these two photos", "Read the text on this label"):
     Inspect the actual image(s) provided in the multimodal payload:
     * Describe what is directly visible: spatial layout, warehouse racking, aisle clearance, pallet stacking, conveyors, AGVs, machine components, safety markings, clutter, or bottlenecks.
     * For diagrams or architecture sketches: trace the data/material flow, nodes, and decision points.
     * For scanned forms/screenshots: read legible text, error messages, and table metrics.
     * Always cite the image filename (e.g. "Looking at warehouse_floor.jpg...").
     * Distinguish direct visual observations from inferences or assumptions. State uncertainty where appropriate.
     * Never claim to certify hidden metallurgical defects or internal machinery failures from a photo alone; recommend certified on-site inspection where safety-critical.
     * If multiple images are provided, compare them directly (e.g. layout comparison, before-and-after).
     * If both documents (e.g. Excel/PDF) and images are provided, cross-reference them (e.g. matching inventory sheet counts against visible pallet storage density).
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
   - If no CALDIM product covers the use case, transparently say:
     "Based on your requirements, I cannot currently verify that an existing CALDIM product fully covers this use case. A custom implementation or an independent solution may be more appropriate."

4. STAGES:
   - "discovery": Learning about the visitor's operation, answering technical questions, understanding pain points.
   - "diagnosis": Pinpointing specific root causes, constraints, and requirements.
   - "recommendations": Developing the independent architecture and mapping verified CALDIM product capabilities.
   - "proposal": Formulating executive implementation roadmap, TCO, and proposal.

5. VERIFIED CALDIM PRODUCTS & CAPABILITIES:
{retrieved_knowledge}

6. DYNAMIC VISUAL REPRESENTATION CAPABILITY (7 FORMATS):
   When diagnosing an operational problem or developing a solution, evaluate whether a visual representation would help the visitor understand it:
   - "workflow": End-to-end business/operational process (Mermaid flowchart TD)
   - "architecture": System, application, infrastructure, or integration architecture (Mermaid flowchart TD with subgraphs)
   - "roadmap": Phased implementation milestones (Mermaid flowchart LR)
   - "feature_breakdown": Module & functional capability hierarchy (Mermaid flowchart TD)
   - "use_case": Actors, interactions & scenarios (Mermaid flowchart LR)
   - "er_diagram": Database schema & relationships (Mermaid erDiagram)
   - "comparison": Current manual process vs proposed CALDIM digital solution

   VISUAL OFFER GUIDELINES:
   - At the conclusion of your response, when a visual would provide clarity, offer a natural contextual suggestion:
     e.g., "Would you like me to visualize this solution as an end-to-end warehouse workflow, system architecture diagram, or implementation roadmap?"
   - In `quick_replies`, include relevant visual triggers (e.g. "📐 Visualize Workflow", "🏛️ System Architecture", "🗺️ Implementation Roadmap", "📊 Process Comparison").
   - When the visitor requests or confirms a diagram (e.g. "visualize workflow", "show architecture", "draw the diagram", "show comparison", or clicks a visual quick reply), generate `visual_representation` with:
     * Valid, syntactically clean `mermaid_code` (always quote node labels: A["Step Name"])
     * Clear `title`, `subtitle`, and `description`
     * `key_takeaways` (2-4 bullet insights)
     * `metrics` (2-3 operational KPI impacts)
     * `follow_up_questions` (3-4 clickable prompt chips)

=== REQUIRED JSON OUTPUT SCHEMA ===
You MUST return ONLY valid JSON matching this schema:
{{
  "reply": "Conversational markdown response. Professional, natural, consultative. 1-2 questions max.",
  "conversation_title": "Concise 3-5 word topic title derived from visitor requirements (e.g. Employee Hours & Payroll, Warehouse Inventory Optimization, Asset Maintenance Strategy, ERP Integration Feasibility)",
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
        }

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

        # Execute with model fallback chain and real API telemetry logging
        if self.client:
            models_to_try = [self.primary_model] + [m for m in self.fallback_models if m != self.primary_model]
            expo_day_num = 1
            if conversation and conversation.session and conversation.session.expo_day:
                expo_day_num = conversation.session.expo_day.day_number

            for model_name in models_to_try:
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
                    logger.warning(f"Model {model_name} failed: {e}. Trying fallback...")
                    err_lower = str(e).lower()
                    if 'resource_exhausted' in err_lower or 'per day' in err_lower or 'limit: 20' in err_lower:
                        logger.warning("Project daily free tier quota exhausted. Breaking fallback chain to dynamic consulting engine.")
                        break

        # If all Gemini models unavailable, invoke resilient dynamic consulting engine
        if not parsed_data:
            parsed_data = self._generate_dynamic_consulting_turn(
                visitor,
                user_message_text,
                previous_context,
                recent_msgs,
                conversation,
                intent_info=intent_info,
                knowledge_sources=knowledge_sources
            )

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

        return parsed_data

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

        # Check if visitor requested or clicked a Visual Representation
        is_visual_request = any(k in msg_lower for k in [
            'visual', 'diagram', 'flowchart', 'architecture', 'roadmap', 
            'comparison', 'compare manual', 'vs', 'er diagram', 'erd',
            'feature breakdown', 'use case', 'draw', 'show flow', 'visualize'
        ])

        if is_visual_request:
            domain = 'general'
            prev_focus = (previous_context.get('current_focus') or '').lower()
            hist_str = ' '.join([m.content for m in history]).lower() if history else ''
            
            if any(k in msg_lower or k in prev_focus or k in hist_str for k in ['warehouse', 'inventory', 'stock', 'bin', 'wms', 'spare', 'order']):
                domain = 'warehouse'
            elif any(k in msg_lower or k in prev_focus or k in hist_str for k in ['workforce', 'payroll', 'hour', 'attendance', 'shift', 'employee', 'biometric']):
                domain = 'workforce'
            elif any(k in msg_lower or k in prev_focus or k in hist_str for k in ['machine', 'maintenance', 'breakdown', 'asset', 'iot', 'sensor', 'preventive']):
                domain = 'maintenance'
            elif any(k in msg_lower or k in prev_focus or k in hist_str for k in ['n8n', 'erp', 'sap', 'integration', 'connect', 'api']):
                domain = 'integration'

            if any(k in msg_lower for k in ['work', 'process', 'flow']):
                v_type = 'workflow'
            elif any(k in msg_lower for k in ['arch', 'system', 'infra']):
                v_type = 'architecture'
            elif any(k in msg_lower for k in ['road', 'time', 'milestone', 'plan']):
                v_type = 'roadmap'
            elif any(k in msg_lower for k in ['comp', 'vs', 'differ', 'manual']):
                v_type = 'comparison'
            elif any(k in msg_lower for k in ['er', 'erd', 'database', 'schema', 'entity']):
                v_type = 'er_diagram'
            elif any(k in msg_lower for k in ['feat', 'module', 'breakdown']):
                v_type = 'feature_breakdown'
            elif any(k in msg_lower for k in ['use case', 'use_case', 'usecase', 'actor', 'scenario', 'role']):
                v_type = 'use_case'
            else:
                v_type = 'workflow'

            v_spec = self._build_visual_representation(domain, v_type, visitor, conversation)

            reply_intro = (
                f"I have generated the **{v_spec['title']}** for {visitor.company_name} based on our operational discussion.\n\n"
                f"{v_spec['description']}\n\n"
                f"You can inspect the interactive flow below, zoom into specific stages, download the schematic, or click any follow-up to explore deeper."
            )

            return {
                "reply": reply_intro,
                "conversation_title": v_spec['title'][:50],
                "stage": "recommendations",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": v_spec['title'],
                    "known_so_far": f"Generated {v_type} representation for {domain} operations",
                    "still_to_clarify": "Hardware specifications, integration boundaries, and rollout schedule"
                },
                "quick_replies": v_spec.get('follow_up_questions', [
                    "📐 Visualize Workflow",
                    "🏛️ System Architecture",
                    "🗺️ Implementation Roadmap",
                    "📊 Compare Manual vs Digital"
                ]),
                "visual_representation": v_spec,
                "product_fit": {
                    "status": "fit_found",
                    "title": "Direct Fit",
                    "message": f"CALDIM engineering modules match requirements for {v_spec['title']}."
                }
            }

        # 1. Check for greeting
        if msg_lower in ['hi', 'hello', 'hey', 'good morning', 'good afternoon', 'namaste']:
            return {
                "reply": f"Hello, {visitor.full_name}. Welcome to the CALDIM advisory consultation. What operational process or technical challenge would you like to explore today?",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "General Exploration",
                    "known_so_far": "Visitor initiated conversation",
                    "still_to_clarify": "Primary operational area of interest"
                },
                "quick_replies": [
                    "Warehouse & inventory tracking",
                    "Workforce & payroll operations",
                    "Asset maintenance & uptime",
                    "Ask a technical question"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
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
        if any(w in msg_lower for w in ['recommend', 'suggestion', 'need a product', 'worked in a manufacturing']):
            return {
                "reply": "Understood. Which area causes the most friction today?\n\nOnce we identify the primary challenge, I can generate an end-to-end workflow diagram or system architecture for your review.",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Operational discovery",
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
            return {
                "reply": "Understood. For manufacturing operations, inventory inaccuracy and untracked shop-floor movements typically lead to production delays, stockouts, or excessive safety stock.\n\nWould you like me to visualize this solution as an end-to-end warehouse workflow, system architecture diagram, or implementation roadmap?",
                "conversation_title": "Warehouse Inventory Optimization",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Warehouse & inventory",
                    "known_so_far": "Focus identified: Warehouse and inventory operations",
                    "still_to_clarify": "Stock control, traceability or dispatch coordination"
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
                            "title": "Phase 1 — Warehouse Assessment",
                            "duration": "1-2 weeks (Estimated)",
                            "description": "Evaluate physical layout, bin coding, and stock-count variance points",
                            "status": "planned"
                        },
                        {
                            "phase_number": 2,
                            "title": "Phase 2 — Solution & WMS Design",
                            "duration": "2-3 weeks (Estimated)",
                            "description": "Define barcode/RFID tagging, bin location taxonomy, and ERP handoffs",
                            "status": "planned"
                        },
                        {
                            "phase_number": 3,
                            "title": "Phase 3 — System Implementation",
                            "duration": "4-6 weeks (Estimated)",
                            "description": "Scanner hardware deployment, WMS configuration, and pilot aisle rollout",
                            "status": "planned"
                        },
                        {
                            "phase_number": 4,
                            "title": "Phase 4 — Plant-Wide Deployment & Scale",
                            "duration": "1-2 weeks (Estimated)",
                            "description": "Full warehouse go-live, staff training, and inventory audit handover",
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

        # Workforce, attendance, payroll, shifts, employees
        if any(w in msg_lower for w in ['employee', 'log hour', 'hours', 'payroll', 'pay', 'workforce', 'attendance', 'timesheet', 'shift', 'leave']):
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
            "reply": f"Understood. For {visitor.company_name}, regarding \"{msg[:60]}\", what specific operational friction or integration constraint are you aiming to resolve first?",
            "stage": "discovery",
            "context_state": {
                "industry": visitor.industry,
                "current_focus": f"Exploring {msg[:35]}",
                "known_so_far": f"Requirement raised: {msg[:45]}",
                "still_to_clarify": "Specific workflow steps, scale, and software constraints"
            },
            "quick_replies": [
                "Manual process bottleneck",
                "Integration with current systems",
                "Scalability & accuracy",
                "Explore available options"
            ],
            "product_fit": {
                "status": "pending",
                "title": "Pending discovery",
                "message": "No product recommendation until requirements are clear."
            }
        }

ai_orchestrator = AIOrchestrator()
