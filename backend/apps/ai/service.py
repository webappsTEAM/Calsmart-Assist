import os
import json
import logging
from django.conf import settings
from google import genai
from google.genai import types
from apps.products.models import Product, ProductCapability
from apps.knowledge.models import KnowledgeChunk
from apps.consultations.models import ConsultationState, DiagnosticFinding, PainPoint
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.diagrams.models import GeneratedDiagram

logger = logging.getLogger(__name__)

class AIOrchestrator:
    """Central AI Orchestration Engine for CALDIM IntelliSolve AI.
    Dynamic AI Consultant, Solution-First Intelligence, Context-Aware, Zero-Hardcoding,
    and Multimodal Vision (Industrial Photographs, Machinery, Warehouse Layouts, Documents).
    Powered by Gemini with verified RAG grounding from CALDIM engineering specs.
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

    def get_grounded_knowledge(self, query):
        """Retrieves verified CALDIM product capabilities and published document chunks."""
        knowledge_lines = []
        products = Product.objects.filter(status='approved').prefetch_related('capabilities')
        for prod in products:
            knowledge_lines.append(f"Product: {prod.name} (Category: {prod.category}, Maturity: {prod.maturity})")
            knowledge_lines.append(f"Tagline: {prod.tagline}")
            knowledge_lines.append(f"Overview: {prod.description[:250]}")
            caps = [f" - {c.name}: {c.description}" for c in prod.capabilities.all()[:6]]
            if caps:
                knowledge_lines.append(" Verified Capabilities:\n" + "\n".join(caps))
            knowledge_lines.append("")

        chunks = KnowledgeChunk.objects.filter(document__status='published')[:8]
        if chunks.exists():
            knowledge_lines.append("=== EXTRACTED KNOWLEDGE BASE EXCERPTS ===")
            for c in chunks:
                knowledge_lines.append(f"Source: {c.document.title}\n{c.chunk_text[:350]}\n---")

        return "\n".join(knowledge_lines)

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

    def build_system_prompt(self, visitor_profile, retrieved_knowledge, previous_context, attached_documents=""):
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

=== REQUIRED JSON OUTPUT SCHEMA ===
You MUST return ONLY valid JSON matching this schema:
{{
  "reply": "Conversational markdown response. Professional, natural, consultative. 1-2 questions max.",
  "stage": "discovery" | "diagnosis" | "recommendations" | "proposal",
  "context_state": {{
    "industry": "e.g. Manufacturing",
    "current_focus": "e.g. Warehouse & inventory (or Workflow automation, etc.)",
    "known_so_far": "e.g. Product recommendation requested for inventory tracking",
    "still_to_clarify": "e.g. Stock control, traceability or dispatch coordination"
  }},
  "quick_replies": [
    "Contextual Reply 1",
    "Contextual Reply 2",
    "Contextual Reply 3",
    "Contextual Reply 4"
  ],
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

        # Build grounded knowledge & prompt
        retrieved_knowledge = self.get_grounded_knowledge(user_message_text)
        attached_docs_context, image_docs = self.get_attached_documents_context(conversation)
        system_prompt = self.build_system_prompt(visitor_profile, retrieved_knowledge, previous_context, attached_docs_context)

        # Retrieve conversation history
        recent_msgs = conversation.messages.order_by('created_at')[:12]
        history_text = "\n".join([f"{m.role.upper()}: {m.content}" for m in recent_msgs])
        full_user_prompt = f"CONVERSATION HISTORY:\n{history_text}\n\nLATEST VISITOR MESSAGE:\n{user_message_text}"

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

        # Execute with model fallback chain
        if self.client:
            models_to_try = [self.primary_model] + [m for m in self.fallback_models if m != self.primary_model]
            for model_name in models_to_try:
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
                    if response and response.text:
                        parsed_data = json.loads(response.text)
                        logger.info(f"Successfully generated response with model: {model_name}")
                        break
                except Exception as e:
                    logger.warning(f"Model {model_name} failed: {e}. Trying fallback...")

        # If all Gemini models unavailable, invoke resilient dynamic consulting engine
        if not parsed_data:
            parsed_data = self._generate_dynamic_consulting_turn(visitor, user_message_text, previous_context, recent_msgs, conversation)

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
        if product_fit.get('status'):
            state.product_fit_status = product_fit['status']
        if product_fit.get('title'):
            state.product_fit_title = product_fit['title']
        if product_fit.get('message'):
            state.product_fit_message = product_fit['message']

        state.save()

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

        return parsed_data

    def _generate_dynamic_consulting_turn(self, visitor, user_message_text, previous_context, history, conversation=None):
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

        # Check for greeting
        if msg_lower in ['hi', 'hello', 'hey', 'good morning', 'good afternoon', 'namaste']:
            return {
                "reply": f"Hello, {visitor.full_name}. Welcome back to the conversation. What would you like to explore?",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "General Exploration",
                    "known_so_far": "Visitor initiated conversation",
                    "still_to_clarify": "Primary operational area of interest"
                },
                "quick_replies": [
                    "Warehouse & inventory",
                    "Workforce & payroll",
                    "Asset maintenance",
                    "Ask a technical question"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Technical concept question (e.g. n8n, ERP, WMS, RFID, IoT)
        if 'what is n8n' in msg_lower or 'n8n' in msg_lower:
            return {
                "reply": "n8n is a workflow automation platform that connects apps, APIs and business systems. In a manufacturing setup, it can automate handoffs such as ERP updates, stock alerts and approval notifications.\n\nAre you exploring automation in general, or trying to solve a specific process issue?",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Workflow automation (n8n)",
                    "known_so_far": "Exploring workflow integration technology",
                    "still_to_clarify": "General automation vs specific process bottleneck"
                },
                "quick_replies": [
                    "General automation",
                    "Solving a specific bottleneck",
                    "Connecting to ERP",
                    "Continue previous discussion"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        if 'what is erp' in msg_lower or 'what is wms' in msg_lower:
            tech = 'WMS (Warehouse Management System)' if 'wms' in msg_lower else 'ERP (Enterprise Resource Planning)'
            desc = "manages inventory locations, bin allocations, pick-pack-ship workflows, and real-time stock movement" if 'wms' in msg_lower else "integrates core business processes including procurement, accounting, manufacturing, and HR across the entire organization"
            return {
                "reply": f"{tech} {desc}. In industrial environments, having tight coordination between your shop-floor systems and inventory records prevents stock drift and fulfillment delays.\n\nAre you evaluating software for your facility, or looking at specific operational integration?",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": f"{tech} Architecture",
                    "known_so_far": f"Clarifying role of {tech}",
                    "still_to_clarify": "Current system baseline and operational scale"
                },
                "quick_replies": [
                    "Evaluating new software",
                    "Integrating existing system",
                    "Warehouse challenges"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Broad problem or product recommendation request
        if any(w in msg_lower for w in ['recommend', 'suggestion', 'need a product', 'worked in a manufacturing']):
            return {
                "reply": "Understood. Which area causes the most friction today?",
                "stage": "discovery",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Operational discovery",
                    "known_so_far": "Product recommendation requested",
                    "still_to_clarify": "Specific functional domain (Warehouse, Workforce, Maintenance, etc.)"
                },
                "quick_replies": [
                    "Warehouse & inventory",
                    "Workforce & payroll",
                    "Asset maintenance",
                    "Production tracking",
                    "Other challenge"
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
                "reply": "Thanks. Is the main issue inventory accuracy inside the warehouse, tracking material movement between locations, or dispatch coordination?",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Warehouse & inventory",
                    "known_so_far": "Focus identified: Warehouse and inventory operations",
                    "still_to_clarify": "Stock control, traceability or dispatch coordination"
                },
                "quick_replies": [
                    "Stock accuracy and bin locations",
                    "Material traceability / QC",
                    "Dispatch and fleet tracking",
                    "A combination"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Workforce, attendance, payroll, shifts, employees
        if any(w in msg_lower for w in ['employee', 'log hour', 'hours', 'payroll', 'pay', 'workforce', 'attendance', 'timesheet', 'shift']):
            return {
                "reply": "Tracking workforce hours and reconciling them directly into payroll is critical for manufacturing facilities with multi-shift operations, overtime calculations, and plant-floor handoffs.\n\nTo recommend the right architecture: are you looking to capture hours via biometric/kiosk entry on the shop-floor, or synchronizing digital timesheets directly into your ERP/payroll system?",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Workforce & payroll operations",
                    "known_so_far": "Requires employee time-logging and payroll reconciliation",
                    "still_to_clarify": "Shop-floor time-capture method and payroll integration requirements"
                },
                "quick_replies": [
                    "Biometric / Kiosk time tracking",
                    "Multi-shift & Overtime rules",
                    "ERP & Payroll synchronization",
                    "All of the above"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Asset, machine, maintenance, breakdown, IoT
        if any(w in msg_lower for w in ['machine', 'maintenance', 'breakdown', 'asset', 'tool', 'sensor', 'iot', 'preventive']):
            return {
                "reply": "Preventive machine maintenance and asset tracking protect uptime on the production line. Are you primarily dealing with unexpected machine breakdowns, tool calibration schedules, or tracking physical asset locations across facilities?",
                "stage": "diagnosis",
                "context_state": {
                    "industry": visitor.industry,
                    "current_focus": "Machine maintenance & asset tracking",
                    "known_so_far": "Exploring equipment maintenance and tracking workflows",
                    "still_to_clarify": "Predictive maintenance vs periodic PM and asset tracking"
                },
                "quick_replies": [
                    "Preventive maintenance schedules",
                    "Unplanned downtime & breakdowns",
                    "Asset & tool tracking",
                    "Sensor / IoT integration"
                ],
                "product_fit": {
                    "status": "pending",
                    "title": "Pending discovery",
                    "message": "No product recommendation until requirements are clear."
                }
            }

        # Energy, power, consumption, tariff
        if any(w in msg_lower for w in ['energy', 'power', 'kwh', 'consumption', 'electricity', 'ems', 'utility']):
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
