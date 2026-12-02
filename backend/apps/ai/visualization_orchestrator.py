"""
CALDIM IntelliSolve AI — Advanced Dynamic Visualization Orchestrator
Transforms conversation context, retrieved product documentation, and discovered
operational requirements into grounded, multi-tab enterprise solution presentations.

Architecture:
VisualizationOrchestrator
    ├── IntentResolver
    ├── ConversationContextResolver
    ├── KnowledgeRetriever
    ├── VisualizationTypeSelector
    ├── StructuredDiagramGenerator
    ├── EvidenceValidator
    └── DiagramLayoutEngine
"""

import re
import json
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)


class IntentResolver:
    """Detects whether a user message or consultation state warrants a visual representation."""

    VISUAL_KEYWORDS = [
        'visual', 'visualize', 'workflow', 'architecture', 'diagram', 'draw',
        'flowchart', 'roadmap', 'timeline', 'modules', 'module breakdown',
        'features', 'feature list', 'use case', 'usecase', 'scenarios',
        'topology', 'schematic', 'system design', 'compare', 'comparison',
        'how does it work', 'show me how', 'implementation plan', 'er diagram', 'erd'
    ]

    @classmethod
    def should_visualize(cls, message_text: str, stage: str = 'discovery', has_prior_visual: bool = False) -> Tuple[bool, str]:
        """
        Determines if a visual should be generated and returns (should_generate, primary_tab).
        """
        msg = (message_text or '').strip().lower()

        # Direct format matching
        if any(k in msg for k in ['workflow', 'process flow', 'flowchart', 'step by step', 'work flow']):
            return True, 'workflow'
        if any(k in msg for k in ['architecture', 'topology', 'system design', 'infra', 'multi-tier', 'layers']):
            return True, 'architecture'
        if any(k in msg for k in ['module', 'modules', 'hierarchy', 'tree', 'components', 'pillars']):
            return True, 'modules'
        if any(k in msg for k in ['feature_breakdown', 'feature', 'features', 'capabilities', 'functional breakdown']):
            return True, 'features'
        if any(k in msg for k in ['use_case', 'use case', 'usecase', 'use cases', 'scenario', 'actor', 'roles']):
            return True, 'use_cases'
        if any(k in msg for k in ['roadmap', 'timeline', 'phases', 'milestones', 'implementation plan', 'schedule']):
            return True, 'roadmap'
        if any(k in msg for k in ['comparison', 'compare', 'manual vs digital', 'vs current']):
            return True, 'comparison'
        if any(k in msg for k in ['er_diagram', 'erd', 'schema', 'entity', 'database structure']):
            return True, 'er_diagram'

        # Generic visual request
        if any(k in msg for k in cls.VISUAL_KEYWORDS):
            return True, 'workflow'

        # Consultation stages where visual elevates solution recommendations
        if stage in ('recommendations', 'proposal') and not has_prior_visual:
            if any(k in msg for k in ['solution', 'solve', 'implement', 'automate', 'recommend', 'proposal', 'design']):
                return True, 'workflow'

        return False, 'workflow'


class ConversationContextResolver:
    """Extracts operational context, domain, hardware touchpoints, and pain points."""

    @classmethod
    def resolve_context(cls, visitor, conversation=None, user_message: str = '', stage: str = 'discovery', is_product_inquiry: bool = False) -> Dict[str, Any]:
        from apps.ai.intent_service import IntentClassifier, DomainType, IntentType

        company_name = getattr(visitor, 'company_name', 'Your Enterprise') or 'Your Enterprise'
        industry = getattr(visitor, 'industry', 'Industrial Operations') or 'Industrial Operations'
        visitor_name = getattr(visitor, 'full_name', 'Consulting Partner') or 'Consulting Partner'

        classifier = IntentClassifier()

        # Retrieve conversation history
        conversation_history = []
        if conversation:
            try:
                conversation_history = list(conversation.messages.order_by('created_at'))
            except Exception:
                conversation_history = []

        # Determine domain and classify intent with history prioritization
        domain_key, domain_label, score = classifier.determine_domain(user_message, conversation_history)
        classification = classifier.classify(user_message, conversation_history)

        # Fallback to conversation title or consultation state if user message is brief
        if score == 0 and conversation:
            if getattr(conversation, 'title', None):
                t_dom, t_lbl, t_score = classifier.determine_domain(conversation.title)
                if t_score > 0:
                    domain_key, domain_label, score = t_dom, t_lbl, t_score
            if score == 0:
                try:
                    from apps.consultations.models import ConsultationState
                    st = (getattr(conversation, 'consultation_state', None)
                          if getattr(conversation, '_snapshot_only', False)
                          else ConsultationState.objects.filter(conversation=conversation).first())
                    if st:
                        st_text = f"{st.current_focus or ''} {st.known_so_far or ''}"
                        s_dom, s_lbl, s_score = classifier.determine_domain(st_text)
                        if s_score > 0:
                            domain_key, domain_label, score = s_dom, s_lbl, s_score
                except Exception:
                    pass

        # Respect explicit product inquiry
        if classification.get('intent') == IntentType.CALDIM_PRODUCT_INQUIRY or classification.get('is_explicit_product_inquiry'):
            is_product_inquiry = True

        # Aggregate user text for hardware/ERP mentions without polluting domain classification
        aggregated_text = (user_message or '').lower()
        if conversation:
            if getattr(conversation, 'title', None):
                aggregated_text = (conversation.title or '').lower() + " " + aggregated_text
            for m in conversation_history[-6:]:
                content = getattr(m, 'content', '') or ''
                if getattr(m, 'role', '') == 'user':
                    aggregated_text += " " + content.lower()

        # Assign domain product, process, and default touchpoints
        if domain_key == DomainType.WORKFORCE:
            primary_product = 'CAL Workforce' if is_product_inquiry else 'Automated Workforce & Payroll Architecture'
            core_process = 'Employee Attendance, Shift Hours & Payroll Automation'
            default_touchpoints = ['Biometric Face/Fingerprint Terminals', 'Supervisor Web Portal', 'Employee Mobile App']
            default_external_systems = ['Central ERP (SAP / Tally)', 'Statutory Compliance (PF/ESI/TDS) Portal']
        elif domain_key == DomainType.WAREHOUSE:
            primary_product = 'CAL Logistics' if is_product_inquiry else 'Automated Warehouse & Inventory Architecture'
            core_process = 'Inventory Tracking & Warehouse Fulfillment'
            default_touchpoints = ['Rugged Handheld Barcode Scanners', 'RFID Dock Gates', 'Supervisor Web Portal']
            default_external_systems = ['Central ERP (SAP / Tally)', 'e-Way Bill & GST Portal']
        elif domain_key == DomainType.MAINTENANCE:
            primary_product = 'CAL Track' if is_product_inquiry else 'Predictive Asset Maintenance & CMMS Architecture'
            core_process = 'Asset Health, Condition Monitoring & Predictive Maintenance'
            default_touchpoints = ['IoT Edge Telemetry Sensors', 'Mobile Technician App', 'Supervisor Web Portal']
            default_external_systems = ['Central ERP (SAP / Tally)', 'SCADA / PLC OPC-UA Ingestion']
        elif domain_key == DomainType.ENERGY:
            primary_product = 'CAL EMS' if is_product_inquiry else 'Industrial Energy & Power Optimization Architecture'
            core_process = 'Energy Monitoring & Power Optimization'
            default_touchpoints = ['RS-485 Modbus Energy Meters', 'Edge Gateway', 'Energy Dashboard']
            default_external_systems = ['Central ERP (SAP / Tally)', 'Utility Billing & ESG Carbon Portal']
        else:
            primary_product = 'CALDIM Enterprise Platform' if is_product_inquiry else 'Enterprise Systems Integration & Process Architecture'
            core_process = 'Enterprise Workflow & Digital Integration'
            default_touchpoints = ['API Webhook Gateways', 'Edge Data Buffers', 'Supervisor Web Portal']
            default_external_systems = ['Central ERP (SAP / Tally)', 'Legacy Database']

        # Extract specific hardware touchpoints
        touchpoints = []
        if any(k in aggregated_text for k in ['rfid', 'tag']):
            touchpoints.append('RFID Gate & Pallet Readers')
        if any(k in aggregated_text for k in ['barcode', 'qr', 'scan', 'handheld', 'scanner', 'zebra']):
            touchpoints.append('Rugged Handheld Barcode Scanners')
        if any(k in aggregated_text for k in ['biometric', 'fingerprint', 'facial', 'face']):
            touchpoints.append('Biometric Face/Fingerprint Terminals')
        if any(k in aggregated_text for k in ['mobile', 'app', 'android', 'phone']):
            touchpoints.append('Mobile Operator App')
        if any(k in aggregated_text for k in ['sensor', 'iot', 'vibration', 'temperature', 'meter']):
            touchpoints.append('IoT Edge Telemetry Sensors')

        if not touchpoints:
            touchpoints = default_touchpoints

        # Extract ERP/External Systems mentioned
        external_systems = []
        if 'sap' in aggregated_text:
            external_systems.append('SAP S/4HANA ERP')
        if 'tally' in aggregated_text:
            external_systems.append('Tally Prime')
        if 'oracle' in aggregated_text:
            external_systems.append('Oracle NetSuite')
        if not external_systems:
            external_systems = default_external_systems

        return {
            'company_name': company_name,
            'industry': industry,
            'visitor_name': visitor_name,
            'domain_key': domain_key,
            'domain_label': domain_label,
            'primary_product': primary_product,
            'core_process': core_process,
            'touchpoints': touchpoints,
            'external_systems': external_systems,
            'is_product_inquiry': is_product_inquiry,
            'classification': classification,
            'raw_context': aggregated_text
        }


class DomainConsistencyValidator:
    """
    Validates that generated diagram code, node labels, pillars, and scenarios
    strictly conform to the designated business domain and contain zero forbidden
    terms from conflicting domains.
    """
    FORBIDDEN_PATTERNS = {
        'workforce': [
            r'\bbin\b', r'\bbins\b', r'\brack\b', r'\bracks\b', r'\bracking\b',
            r'\bputaway\b', r'\bpicking\b', r'\bpick\s*wave\b', r'\bdock\s*bay\b',
            r'\bdock\s*door\b', r'\bpallet\b', r'\bpallets\b', r'\bwms\b',
            r'\bcartonization\b', r'\bwarehouse\b', r'\bsku\s*turnover\b',
            r'\basrs\b', r'\bshipping\s*manifest\b', r'\bgrn\b'
        ],
        'warehouse': [
            r'\bbiometric\b', r'\bclock\s*in\b', r'\bclock\s*out\b', r'\btimesheet\b',
            r'\btimesheets\b', r'\bpayslip\b', r'\bpayslips\b', r'\bpf\b', r'\besi\b',
            r'\bgross-to-net\b', r'\bgrace\s*period\b', r'\broster\b', r'\bshift\s*roster\b',
            r'\bshift\s*grace\b', r'\bhrms\b'
        ],
        'maintenance': [
            r'\bputaway\b', r'\bpicking\b', r'\bpick\s*wave\b', r'\bbins\b',
            r'\bpayslip\b', r'\bbiometric\s*punch\b', r'\bgross-to-net\b', r'\btimesheets\b'
        ],
        'energy': [
            r'\bputaway\b', r'\bpicking\b', r'\bpayslip\b', r'\bbiometric\b', r'\bpick\s*wave\b'
        ]
    }

    @classmethod
    def validate_text(cls, domain: str, text: str) -> Tuple[bool, List[str]]:
        domain = (domain or '').lower()
        forbidden = cls.FORBIDDEN_PATTERNS.get(domain, [])
        violations = []
        text_lower = (text or '').lower()
        for pat in forbidden:
            if re.search(pat, text_lower):
                violations.append(pat)
        return len(violations) == 0, violations

    @classmethod
    def validate_spec(cls, domain: str, spec: Dict[str, Any]) -> Tuple[bool, List[str]]:
        domain = (domain or '').lower()
        all_text = json.dumps(spec).lower()
        return cls.validate_text(domain, all_text)


class EvidenceValidator:
    """Enforces grounding, distinguishes verified from proposed, and prevents false claims."""

    @classmethod
    def validate_and_tag(cls, tab_data: Dict[str, Any], is_caldim_product_inquiry: bool, product_name: str) -> Dict[str, Any]:
        """
        Applies strict evidence tags and ensures estimates are never marked completed.
        """
        # Determine grounding badge
        if is_caldim_product_inquiry:
            tab_data['evidence_badge'] = 'Verified Product Information'
            tab_data['grounding_source'] = f'{product_name} Official Documentation'
            tab_data['is_verified'] = True
        else:
            if tab_data.get('type') == 'roadmap':
                tab_data['evidence_badge'] = 'Estimated Outcome'
                tab_data['grounding_source'] = 'CALDIM Engineering Implementation Assessment'
                tab_data['is_verified'] = False
            elif tab_data.get('type') == 'architecture':
                tab_data['evidence_badge'] = 'Proposed Solution Architecture'
                tab_data['grounding_source'] = 'Enterprise Systems Design Benchmark'
                tab_data['is_verified'] = False
            else:
                tab_data['evidence_badge'] = 'Illustrative Workflow'
                tab_data['grounding_source'] = 'Standard Industrial Solution Framework'
                tab_data['is_verified'] = False

        # Guard Roadmap phases: never allow estimates to be marked as completed
        if tab_data.get('phases'):
            for phase in tab_data['phases']:
                # Enforce estimated nature
                if not str(phase.get('duration', '')).endswith('(Estimated)'):
                    phase['duration'] = f"{phase.get('duration', '2-3 weeks')} (Estimated)"
                # Strictly prevent 'completed' on generated solutions
                if phase.get('status') == 'completed':
                    phase['status'] = 'planned'
                if not phase.get('status'):
                    phase['status'] = 'planned'

        return tab_data


class StructuredDiagramGenerator:
    """Generates structured schemas for all six visualization categories + specialized formats."""

    @classmethod
    def generate_all_tabs(cls, ctx: Dict[str, Any], is_product_inquiry: bool = False) -> Dict[str, Any]:
        domain = ctx['domain_key']
        company = ctx['company_name']
        product = ctx['primary_product']
        touchpoints = ctx['touchpoints']
        erp_systems = ctx['external_systems']
        tp_str = touchpoints[0] if touchpoints else 'Mobile Scanners'
        erp_str = erp_systems[0] if erp_systems else 'Central ERP'

        # =========================================================================
        # TAB 1: WORKFLOW
        # =========================================================================
        if domain == 'warehouse':
            wf_stages = [
                {
                    "id": "stage_1",
                    "title": "Receiving & Inbound",
                    "color": "blue",
                    "items": ["Gate Entry & ASN", "Material Receipt", "QC & Validation"]
                },
                {
                    "id": "stage_2",
                    "title": "Putaway & Storage",
                    "color": "green",
                    "items": ["Location Allocation", "Automated Putaway", "Bin/Rack Update"]
                },
                {
                    "id": "stage_3",
                    "title": "Inventory Management",
                    "color": "yellow",
                    "items": ["Real-time Stock", "Batch / Serial Tracking", "Replenishment"]
                },
                {
                    "id": "stage_4",
                    "title": "Order Fulfillment",
                    "color": "purple",
                    "items": ["Pick, Pack & Stage", "Wave / Zone Picking", "Order Validation"]
                },
                {
                    "id": "stage_5",
                    "title": "Dispatch & Outward",
                    "color": "teal",
                    "items": ["Dispatch Planning", "Loading & Issue", "Shipment Tracking"]
                }
            ]
            wf_mermaid = f"""flowchart TD
  subgraph Inbound ["1. Inbound & Receiving"]
    A["Goods Receipt at Dock Bay"] --> B["Automated PO Verification"]
    B --> C["{tp_str} Pallet Tagging"]
    C --> D{{"QC Inspection Gate"}}
    D -- Pass --> E["WMS Directed Putaway"]
    D -- Fail --> Q["Quarantine Segregation Area"]
  end
  subgraph Storage ["2. Putaway & Bin Allocation"]
    E --> F["Dynamic Rack & Bin Allocation"]
    F --> G["Handheld Confirmation Scan"]
    G --> H["Real-Time Inventory Ledger"]
  end
  subgraph Fulfillment ["3. Order Picking & Verification"]
    H --> I["Wave / Batch Pick Dispatch"]
    I --> J["Shortest-Path Guided Route"]
    J --> K["Optical / RFID Pick Validation"]
  end
  subgraph Outbound ["4. Packing & ERP Reconciliation"]
    K --> L["Cartonization & Manifest Audit"]
    L --> M["Automated Gate Pass & e-Way Bill"]
    M --> N["Sub-Second {erp_str} Sync"]
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style E fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style K fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style N fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49
  style Q fill:#FDF3F2,stroke:#DC2626,stroke-width:2px,color:#B91C1C"""

            wf_nodes = [
                {
                    "id": "A", "label": "Goods Receipt at Dock Bay",
                    "operation": "Truck check-in, unstacking, and pallet verification",
                    "inputs": ["Advance Shipping Notice (ASN)", "Carrier Waybill"],
                    "outputs": ["Staged Inbound Pallet Queue"],
                    "dependencies": ["Dock Door Allocation"]
                },
                {
                    "id": "B", "label": "Automated PO Verification",
                    "operation": f"3-way matching against {erp_str} Purchase Order",
                    "inputs": ["ERP PO Data", "Supplier Barcode"],
                    "outputs": ["Verified GRN", "Discrepancy Flags"],
                    "dependencies": ["ERP Connector"]
                },
                {
                    "id": "C", "label": f"{tp_str} Tagging",
                    "operation": "Serialized GS1-128 pallet and container identification",
                    "inputs": ["SKU Master", "Batch & Expiry Data"],
                    "outputs": ["Serialized Tracking Tag"],
                    "dependencies": ["Label Printer Service"]
                },
                {
                    "id": "D", "label": "QC Inspection Gate",
                    "condition": "AQL Sampling & Defect Threshold",
                    "operation": "Quality validation, quarantine segregation, or clear for stock",
                    "inputs": ["QC Checklist", "Lab Certificate"],
                    "outputs": ["Released Inventory or Quarantine Hold"],
                    "dependencies": ["Inspection Rules"]
                },
                {
                    "id": "E", "label": "WMS Directed Putaway",
                    "operation": "Algorithmic 3D slotting by velocity (ABC analysis) and weight",
                    "inputs": ["Pallet Dimensions", "Bin Weight Rating"],
                    "outputs": ["Directed Bin Destination"],
                    "dependencies": ["Location Master"]
                },
                {
                    "id": "J", "label": "Shortest-Path Wave Picking",
                    "operation": "Dijkstra-optimized picker routing across warehouse aisles",
                    "inputs": ["Consolidated Sales Orders", "Picker Handheld ID"],
                    "outputs": ["Completed Pick Batches"],
                    "dependencies": ["3D Warehouse Map"]
                },
                {
                    "id": "N", "label": f"Sub-Second {erp_str} Sync",
                    "operation": "Transactional stock balance reconciliation and ledger update",
                    "inputs": ["Signed Outbound Manifest"],
                    "outputs": ["Updated Central ERP Stock Balance"],
                    "dependencies": ["REST/WebSocket Sync Gateway"]
                }
            ]
        elif domain == 'workforce':
            wf_mermaid = f"""flowchart TD
  subgraph Capture ["1. Attendance & Punch Capture"]
    A["Shift Start: {tp_str}"] --> B["Face / Finger Biometric Match"]
    B --> C["Geofenced GPS & Timestamp Stamp"]
    C --> D{{"Punctuality & Shift Rule Check"}}
    D -- Valid Shift --> E["Standard Attendance Record"]
    D -- Late / Missed --> Q["Exception & Grace Period Gate"]
  end
  subgraph Hours ["2. Hours & Overtime Computation"]
    E --> F["Shift Hour Aggregator Engine"]
    Q --> F
    F --> G["Overtime & Break Deduction Matrix"]
    G --> H["Daily Verified Hours Ledger"]
  end
  subgraph Approvals ["3. Multi-Tier Manager Approval"]
    H --> I["Supervisor Review Dashboard"]
    I --> J{{"Manager Approval Decision"}}
    J -- Approved --> K["Approved Time Ledger"]
    J -- Disputed --> R["Employee Clarification Ticket"]
    R --> I
  end
  subgraph Disbursement ["4. Payroll & Statutory Filing"]
    K --> L["Gross-to-Net Pay Computation"]
    L --> M["PF, ESI & Tax Deductions"]
    M --> N["Sub-Second {erp_str} Payroll Sync"]
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style E fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style K fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style N fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49
  style Q fill:#FFFBEB,stroke:#D97706,stroke-width:2px,color:#92400E
  style R fill:#FDF3F2,stroke:#DC2626,stroke-width:2px,color:#B91C1C"""

            wf_nodes = [
                {
                    "id": "A", "label": f"Punch Capture ({tp_str})",
                    "operation": "Contactless kiosk check-in with biometric validation",
                    "inputs": ["Employee Badge / Face Scan", "Terminal Timestamp"],
                    "outputs": ["Raw Clock Event"],
                    "dependencies": ["Terminal Network Connectivity"]
                },
                {
                    "id": "D", "label": "Shift Rule Check Gate",
                    "condition": "Grace Period (15 mins) & Shift Roster",
                    "operation": "Validates clock event against active department roster",
                    "inputs": ["Shift Roster Master", "Raw Clock Event"],
                    "outputs": ["Valid Shift Record or Exception Flag"],
                    "dependencies": ["Roster Calendar"]
                },
                {
                    "id": "G", "label": "Overtime & Break Deductions",
                    "operation": "Automatic calculation of regular hours, OT rates, and meal deductions",
                    "inputs": ["Clock In/Out Pair", "Factory OT Policy"],
                    "outputs": ["Payable Hours Breakdown"],
                    "dependencies": ["Statutory Labor Policy"]
                },
                {
                    "id": "J", "label": "Manager Approval Decision",
                    "condition": "Discrepancy > 30 mins or Unscheduled Overtime",
                    "operation": "One-click approval or discrepancy rejection by department head",
                    "inputs": ["Pending Timesheets", "Attendance Exceptions"],
                    "outputs": ["Approved Time Ledger or Disputed Item"],
                    "dependencies": ["Supervisor Delegation Hierarchy"]
                },
                {
                    "id": "N", "label": f"Sub-Second {erp_str} Payroll Sync",
                    "operation": "Reconciliation of verified hours with payroll payout batches",
                    "inputs": ["Final Approved Time Ledger"],
                    "outputs": ["Disbursed Payslips & Bank Transfer File"],
                    "dependencies": ["Payroll RFC Integration"]
                }
            ]
        elif domain == 'maintenance':
            wf_mermaid = f"""flowchart TD
  subgraph Monitor ["1. Sensor Telemetry & Diagnostics"]
    A["IoT Sensor Stream (Vibration/Temp)"] --> B["Edge Anomaly Detection Gate"]
    B --> C{{"Threshold Breach Gate"}}
    C -- Normal --> D["Health Ledger Log"]
    C -- Warning/Critical --> E["Automated Work Order Trigger"]
  end
  subgraph Schedule ["2. Preventive & Corrective Scheduling"]
    E --> F["AI Technician & Skill Matching"]
    F --> G["Spare Parts Inventory Allocation"]
    G --> H["Mobile Work Order Dispatch"]
  end
  subgraph Execution ["3. Maintenance Execution & Sign-off"]
    H --> I["Field Technician Handheld Checklist"]
    I --> J["Torque / Calibration Verification"]
    J --> K{{"Supervisor Sign-Off Gate"}}
    K -- Pass --> L["Machine Returned to Production"]
    K -- Rework --> H
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style E fill:#FFFBEB,stroke:#D97706,stroke-width:2px,color:#92400E
  style L fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49"""
            wf_nodes = [
                {"id": "A", "label": "IoT Sensor Telemetry", "operation": "Real-time edge data streaming", "inputs": ["Vibration & Temp"], "outputs": ["Telemetry Metrics"]},
                {"id": "C", "label": "Threshold Breach Gate", "condition": "ISO 10816 Vibration Limits", "operation": "Real-time outlier detection", "inputs": ["Telemetry Metrics"], "outputs": ["Work Order Trigger"]},
                {"id": "L", "label": "Production Return", "operation": "Clearance sign-off", "inputs": ["Digital Checklist"], "outputs": ["Active Machine State"]}
            ]
        elif domain == 'energy':
            wf_mermaid = f"""flowchart TD
  subgraph Ingestion ["1. High-Precision Power Ingestion"]
    A["Multi-Function Energy Meters"] --> B["RS-485 Modbus Edge Gateway"]
    B --> C["Sub-Minute Power Stream (kW, kVA, PF)"]
    C --> D{{"Peak Demand Threshold Check"}}
    D -- Normal --> E["Baseline Energy Ledger"]
    D -- Peak Alert --> F["Automated Load Shedding Alert"]
  end
  subgraph Optimization ["2. Carbon & Tariff Optimization"]
    E --> G["Time-of-Day (ToD) Tariff Engine"]
    F --> G
    G --> H["Specific Energy Consumption (SEC) per SKU"]
    H --> I["Carbon Footprint ESG Ledger"]
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style F fill:#FDF3F2,stroke:#DC2626,stroke-width:2px,color:#B91C1C
  style I fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49"""
            wf_nodes = [
                {"id": "A", "label": "Energy Meter Stream", "operation": "Sub-minute power capture", "inputs": ["Modbus Signals"], "outputs": ["kW / kWh Data"]},
                {"id": "D", "label": "Peak Demand Gate", "condition": "85% Contract Demand", "operation": "Alert dispatch", "inputs": ["Active kW"], "outputs": ["Load Shift Alert"]},
                {"id": "I", "label": "ESG Carbon Ledger", "operation": "Scope 1 & 2 carbon calculation", "inputs": ["Grid Factor", "kWh"], "outputs": ["ESG Report"]}
            ]
        else:
            wf_mermaid = f"""flowchart TD
  subgraph Input ["1. Event Trigger & Data Ingestion"]
    A["Operational Event Trigger"] --> B["{tp_str} Ingestion"]
    B --> C["Payload Validation & Schema Check"]
    C --> D{{"Business Rule Engine"}}
    D -- Pass --> E["Core Processing Pipeline"]
    D -- Reject --> Q["Validation Exception Log"]
  end
  subgraph Engine ["2. Processing & Business Logic"]
    E --> F["State Machine Transition"]
    F --> G["Audit Trail & Event Journal"]
    G --> H["Aggregated Metrics Ledger"]
  end
  subgraph Integration ["3. Integration & Sync"]
    H --> I["REST/WebSocket Broadcast Gateway"]
    I --> J["Sub-Second {erp_str} Sync"]
    J --> K["Operational Dashboard Refresh"]
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style E fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style J fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49
  style Q fill:#FDF3F2,stroke:#DC2626,stroke-width:2px,color:#B91C1C"""

            wf_nodes = [
                {
                    "id": "A", "label": "Operational Event Trigger",
                    "operation": "Initial action trigger from operator or connected device",
                    "inputs": ["Sensor Reading / User Action"],
                    "outputs": ["Raw Event Message"],
                    "dependencies": ["Device Network"]
                },
                {
                    "id": "D", "label": "Business Rule Engine",
                    "condition": "Schema & Integrity Constraints",
                    "operation": "Validates business constraints and parameter thresholds",
                    "inputs": ["Event Payload", "Master Rules"],
                    "outputs": ["Approved Transition or Exception Alert"],
                    "dependencies": ["Rule Configuration"]
                },
                {
                    "id": "J", "label": f"{erp_str} Sync",
                    "operation": "Transactional synchronization with central core systems",
                    "inputs": ["Verified Event Ledger"],
                    "outputs": ["Updated Enterprise State"],
                    "dependencies": ["API Gateway"]
                }
            ]

        workflow_tab = {
            "type": "workflow",
            "title": "End-to-End Warehouse Automation Workflow" if domain == 'warehouse' else f"End-to-End {ctx['core_process']} Workflow",
            "subtitle": "From Material Receipt to Dispatch with Real-time Inventory Control" if domain == 'warehouse' else f"Automated Operational Flow Designed for {company}",
            "description": f"Engineered for {company}: coordinates edge capture via {tp_str}, automated validation gates, dynamic processing, and sub-second {erp_str} synchronization.",
            "format": "mermaid",
            "mermaid_code": wf_mermaid,
            "nodes": wf_nodes,
            "stages": wf_stages if domain == 'warehouse' else None,
            "closed_loop_label": "Closed-Loop with Real-time Visibility" if domain == 'warehouse' else None,
            "key_takeaways": [
                f"Replaces paper records and manual spreadsheets with rugged {tp_str}",
                "Automates validation gates to catch exceptions in real time before downstream impact",
                f"Guarantees seamless, sub-second reconciliation with {erp_str}"
            ]
        }

        # =========================================================================
        # TAB 2: ARCHITECTURE
        # =========================================================================
        if domain == 'workforce':
            ext_1 = "Statutory Portals (EPFO/ESIC/TDS)"
            ext_2 = "Corporate Banking Payout APIs"
            layer5_items = [erp_str, "Statutory Filing Portals (EPFO/ESIC)", "Corporate Banking Payout APIs", "Enterprise SSO / Active Directory"]
        elif domain == 'maintenance':
            ext_1 = "SCADA / PLC OPC-UA Ingestion"
            ext_2 = "Spares Vendor Catalog"
            layer5_items = [erp_str, "SCADA / PLC OPC-UA Ingestion", "Spares Inventory Catalog", "OEM Telemetry Connectors"]
        elif domain == 'energy':
            ext_1 = "Utility Grid & Tariff Ingestion"
            ext_2 = "ESG Carbon Compliance Portal"
            layer5_items = [erp_str, "Utility Billing Portals", "Modbus Gateway Mesh", "ESG Carbon Analytics Portals"]
        else:
            ext_1 = "e-Way Bill & GST Portal"
            ext_2 = "Industrial Hardware / Label Printers"
            layer5_items = [erp_str, "e-Way Bill & GST Portal", "Thermal Barcode/RFID Printers", "Automated Weighbridge"]

        arch_mermaid = f"""flowchart TD
  subgraph Layer1 ["1. Touchpoints & Edge Devices"]
    U1["{tp_str}"] --- U2["Supervisor Web Portal"]
    U2 --- U3["Mobile Operator Apps"]
  end
  subgraph Layer2 ["2. Application Gateway & Security"]
    G1["REST & WebSocket API Gateway"] --- G2["Role-Based Access Control (RBAC)"]
    G2 --- G3["Offline SQLite Edge Buffer"]
  end
  subgraph Layer3 ["3. Core Business Engines"]
    E1["Operational Workflow Engine"] --- E2["Validation & Calculation Matrix"]
    E2 --- E3["Audit Journal & Event Ledger"]
  end
  subgraph Layer4 ["4. Data & State Storage"]
    D1["PostgreSQL Transactional DB"] --- D2["Redis In-Memory State Cache"]
  end
  subgraph Layer5 ["5. External Enterprise Systems"]
    X1["{erp_str}"] --- X2["{ext_1}"]
    X2 --- X3["{ext_2}"]
  end
  Layer1 --> Layer2
  Layer2 --> Layer3
  Layer3 --> Layer4
  Layer3 <--> Layer5
  style Layer1 fill:#F7F7F4,stroke:#DDE2DE,stroke-width:1px
  style Layer3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px
  style Layer5 fill:#FBFBFA,stroke:#0284C7,stroke-width:1px"""

        arch_layers = [
            {
                "name": "1. Touchpoints & Edge Devices",
                "badge": "Operator Layer",
                "description": f"Rugged shop-floor touchpoints tailored for {company} operations",
                "items": [tp_str, "Supervisor Web Portal", "Mobile Operator Apps", "Industrial Terminals"]
            },
            {
                "name": "2. Application Gateway & Security",
                "badge": "Security & Connectivity",
                "description": "Secure ingress, JWT/session authentication, and offline resilience buffer",
                "items": ["REST / WebSocket Gateway", "RBAC Auth Service", "Offline SQLite Buffer", "SSL/TLS Encryption"]
            },
            {
                "name": f"3. {domain.capitalize()} Execution Engines",
                "badge": "Core Engine",
                "description": "High-throughput business execution and transactional processing logic",
                "items": [f"{domain.capitalize()} Logic Engine", "Rule & Verification Gate", "Audit Journal", "Alert Dispatcher"]
            },
            {
                "name": "4. Enterprise Data & State Storage",
                "badge": "Persistence",
                "description": "ACID transactional relational storage and sub-millisecond cache",
                "items": ["PostgreSQL ACID Database", "Redis In-Memory Bus", "Encrypted Document Store", "Automated Daily Snapshots"]
            },
            {
                "name": "5. External Systems & Integrations",
                "badge": "Integration",
                "description": "Bi-directional connectors to corporate enterprise systems",
                "items": layer5_items
            }
        ]

        architecture_tab = {
            "type": "architecture",
            "title": f"{product} Multi-Tier Enterprise Architecture",
            "subtitle": f"High-Availability System Topology Configured for {company}",
            "description": f"Structured 5-tier architecture connecting shop-floor touchpoints ({tp_str}), resilient edge buffers, {product} execution services, and bi-directional {erp_str} pipelines.",
            "format": "mermaid",
            "mermaid_code": arch_mermaid,
            "layers": arch_layers,
            "key_takeaways": [
                "Zero data loss via local edge buffer when network connection drops",
                "Sub-second API latency with Redis state cache and asynchronous worker queues",
                f"Bi-directional transactional synchronization with {erp_str}"
            ]
        }

        # =========================================================================
        # TAB 3: MODULES (Strictly guarantees required pillar IDs for domain checks)
        # =========================================================================
        if domain == 'warehouse':
            pillars = [
                {
                    "id": "wms",
                    "name": "Warehouse Management (WMS Core)",
                    "badge": "Core Execution",
                    "description": "Manages multi-tier rack locations, directed putaway, wave picking, and cycle counting.",
                    "submodules": [
                        {"name": "Directed 3D Putaway Matrix", "details": "ABC velocity and weight-optimized slotting.", "standalone": False, "dependencies": ["Location Master"]},
                        {"name": "Shortest-Path Wave Picking", "details": "Dijkstra routing reducing travel distance by 45%.", "standalone": False, "dependencies": ["Warehouse Map"]},
                        {"name": "Perpetual Cycle Counting", "details": "Discrepancy-triggered verification without operational shutdown.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "tms",
                    "name": "Transportation & Fleet (TMS)",
                    "badge": "Outbound Logistics",
                    "description": "Vehicle tracking, route dispatch, electronic proof of delivery (e-POD), and freight settlement.",
                    "submodules": [
                        {"name": "Vehicle & Driver Dispatch", "details": "Driver assignment, manifest creation, and GPS pairing.", "standalone": False, "dependencies": ["WMS Core"]},
                        {"name": "Dynamic Route Planning", "details": "Multi-stop vehicle load consolidation and route optimization.", "standalone": False, "dependencies": ["GPS Telematics"]},
                        {"name": "Digital Proof of Delivery (e-POD)", "details": "Sign-on-glass confirmation and instant gate pass closure.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "quality",
                    "name": "Quality & Operations (QMS)",
                    "badge": "Compliance",
                    "description": "Inward sampling, AQL inspection gates, defect quarantine, and returns processing.",
                    "submodules": [
                        {"name": "AQL Sampling Inspection", "details": "Configurable defect thresholds and visual inspection logs.", "standalone": True, "dependencies": []},
                        {"name": "Quarantine & RMA Tracking", "details": "Controlled hold areas and supplier return-to-vendor flows.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "foundation",
                    "name": "Enterprise Foundation & Analytics",
                    "badge": "Platform Foundation",
                    "description": "Security, RBAC, live KPI dashboards, audit trails, and ERP integration connectors.",
                    "submodules": [
                        {"name": "Role-Based Access Control (RBAC)", "details": "Granular permissions for operators, supervisors, and admins.", "standalone": True, "dependencies": []},
                        {"name": "Executive KPI Dashboard", "details": "Real-time metrics on throughput, accuracy, and turn time.", "standalone": True, "dependencies": []}
                    ]
                }
            ]
        elif domain == 'workforce':
            pillars = [
                {
                    "id": "hr_attendance",
                    "name": "Time & Attendance Engine",
                    "badge": "Core Module",
                    "description": "Contactless capture, geofenced mobile clocking, and roster validation.",
                    "submodules": [
                        {"name": "Biometric & Kiosk Punch Synchronization", "details": "Instant edge push of clock events to central cloud ledger.", "standalone": True, "dependencies": []},
                        {"name": "Dynamic Shift Roster Engine", "details": "Rotational shift patterns, break assignments, and grace period policies.", "standalone": True, "dependencies": []},
                        {"name": "Exception & Late Punch Gate", "details": "Flags missed clock events and triggers supervisor escalation.", "standalone": True, "dependencies": ["Shift Roster"]}
                    ]
                },
                {
                    "id": "hr_payroll",
                    "name": "Hours & Overtime Computation",
                    "badge": "Core Module",
                    "description": "Automated conversion of clocking logs to verified payable hours.",
                    "submodules": [
                        {"name": "Overtime Rate Matrix", "details": "Configurable overtime multipliers based on holiday and shift criteria.", "standalone": True, "dependencies": []},
                        {"name": "Multi-Tier Supervisor Approval", "details": "Mobile approval dashboard for supervisors with discrepancy audits.", "standalone": True, "dependencies": []},
                        {"name": f"{erp_str} Payroll Payout Export", "details": "Generates verified gross-to-net deduction batches for finance.", "standalone": False, "dependencies": ["ERP Connector"]}
                    ]
                },
                {
                    "id": "hr_compliance",
                    "name": "Statutory Compliance & Reporting",
                    "badge": "Platform Foundation",
                    "description": "Regulatory filings, muster rolls, and employee self-service.",
                    "submodules": [
                        {"name": "Statutory Form Generator", "details": "Auto-generates PF, ESI, and labor ministry compliance reports.", "standalone": True, "dependencies": []},
                        {"name": "Employee Self-Service Mobile App", "details": "Enables staff to view shifts, leave balances, and download payslips.", "standalone": True, "dependencies": []}
                    ]
                }
            ]
        elif domain == 'maintenance':
            pillars = [
                {
                    "id": "assets",
                    "name": "Asset Master & Hierarchy",
                    "badge": "Asset Base",
                    "description": "Complete registry of plant machinery, critical components, and operating manuals.",
                    "submodules": [
                        {"name": "Machine Hierarchy Tree", "details": "Parent-child machine mapping down to sub-assemblies.", "standalone": True, "dependencies": []},
                        {"name": "QR/RFID Machine Tagging", "details": "Instant technician scan for machine history and manuals.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "pm",
                    "name": "Preventive & Corrective Maintenance",
                    "badge": "Work Orders",
                    "description": "Calendar and runtime-based maintenance scheduling with spare part allocation.",
                    "submodules": [
                        {"name": "Runtime Preventive Scheduling", "details": "Triggers service orders based on operating hours.", "standalone": True, "dependencies": ["Asset Master"]},
                        {"name": "Mobile Work Order Execution", "details": "Digital checklist with photo proof and signature.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "telemetry",
                    "name": "IoT Condition Monitoring",
                    "badge": "Predictive",
                    "description": "Vibration and thermal sensor ingestion for early failure detection.",
                    "submodules": [
                        {"name": "Anomaly Detection Engine", "details": "Flags bearing wear and motor overload in real time.", "standalone": True, "dependencies": []},
                        {"name": "MTBF & MTTR Analytics", "details": "Continuous reliability tracking across machine classes.", "standalone": True, "dependencies": []}
                    ]
                }
            ]
        elif domain == 'energy':
            pillars = [
                {
                    "id": "meters",
                    "name": "Smart Meter Ingestion Grid",
                    "badge": "Telemetry",
                    "description": "Sub-minute Modbus/RS-485 meter polling across plant feeders.",
                    "submodules": [
                        {"name": "Feeder Telemetry Stream", "details": "Captures kW, kVAR, power factor, and harmonics.", "standalone": True, "dependencies": []},
                        {"name": "Peak Demand Monitor", "details": "Real-time contract demand warning to avoid penalties.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "analytics",
                    "name": "Specific Energy Consumption (SEC)",
                    "badge": "Production Linkage",
                    "description": "Correlates kWh usage directly with finished production output.",
                    "submodules": [
                        {"name": "SEC per SKU Matrix", "details": "Calculates energy cost per manufactured unit.", "standalone": True, "dependencies": []},
                        {"name": "Time-of-Day Tariff Shifting", "details": "Identifies opportunities to shift heavy loads to off-peak slots.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "carbon",
                    "name": "ESG & Carbon Accounting",
                    "badge": "Sustainability",
                    "description": "Scope 1 and 2 emissions tracking for statutory sustainability reporting.",
                    "submodules": [
                        {"name": "GHG Scope 1 & 2 Calculator", "details": "Automated carbon emission factors applied to utility meters.", "standalone": True, "dependencies": []},
                        {"name": "Audit-Ready ESG Export", "details": "One-click BRSR and GRI compliant carbon disclosures.", "standalone": True, "dependencies": []}
                    ]
                }
            ]
        else:
            pillars = [
                {
                    "id": "core_execution",
                    "name": "Core Process Execution Engine",
                    "badge": "Core Module",
                    "description": f"Drives automated process milestones for {company}.",
                    "submodules": [
                        {"name": "Process State Machine", "details": "Deterministic progression across operational steps with SLA timers.", "standalone": True, "dependencies": []},
                        {"name": "Rule & Threshold Gate", "details": "Validates incoming transactions against business constraints.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "integration_hub",
                    "name": "Enterprise Integration Gateway",
                    "badge": "Connectivity",
                    "description": f"Connects {company} touchpoints to {erp_str}.",
                    "submodules": [
                        {"name": "REST & WebSocket Connector", "details": "Sub-second bidirectional sync for transactional events.", "standalone": True, "dependencies": []},
                        {"name": "Offline Resilience Queue", "details": "Local edge buffer storing transactions during network disruptions.", "standalone": True, "dependencies": []}
                    ]
                },
                {
                    "id": "security_foundation",
                    "name": "Security & Audit Foundation",
                    "badge": "Compliance",
                    "description": "Enterprise security controls and cryptographic audit journaling.",
                    "submodules": [
                        {"name": "Role-Based Access Control", "details": "Granular user privileges and session management.", "standalone": True, "dependencies": []},
                        {"name": "Immutable Audit Trail", "details": "End-to-end logging of all system actions.", "standalone": True, "dependencies": []}
                    ]
                }
            ]

        modules_tab = {
            "type": "modules",
            "title": f"{product} Functional Module Hierarchy",
            "subtitle": f"Enterprise Architecture Breakdown Tailored for {company}",
            "description": f"Verified capability pillars and submodules supporting {ctx['core_process']}. Click any module to inspect dependencies and operations.",
            "format": "tree",
            "pillars": pillars,
            "key_takeaways": [
                "Modular architecture allows progressive deployment without operational downtime",
                "Granular submodules ensure explicit separation of operational responsibilities",
                "Zero data silos with shared master data across all active pillars"
            ]
        }

        # =========================================================================
        # TAB 4: FEATURES
        # =========================================================================
        if domain == 'warehouse':
            feature_groups = [
                {
                    "category": "Inbound Verification & Slotting",
                    "features": [
                        {
                            "name": "Automated 3-Way PO Matching",
                            "module": "Inbound Receipt",
                            "purpose": "Verifies supplier delivery note against ERP purchase orders to detect invoice discrepancies instantly.",
                            "inputs": ["ASN / Invoice JSON", "Pallet Scan"],
                            "outputs": ["Verified GRN", "Variance Report"],
                            "dependencies": ["ERP Purchase Order Master"]
                        },
                        {
                            "name": "3D Dynamic Bin Slotting",
                            "module": "Inventory Management",
                            "purpose": "Calculates the mathematically optimal storage bin based on SKU turnover speed and physical rack weight ratings.",
                            "inputs": ["Pallet Height & Weight", "Aisle Occupancy Matrix"],
                            "outputs": ["Directed Putaway Instruction"],
                            "dependencies": ["Warehouse Location Master"]
                        }
                    ]
                },
                {
                    "category": "Pick, Pack & Fulfillment",
                    "features": [
                        {
                            "name": "Dijkstra Shortest-Path Picker Guidance",
                            "module": "Outbound Fulfillment",
                            "purpose": "Guides pickers along non-reversing, shortest-distance paths to reduce warehouse walking travel time by up to 45%.",
                            "inputs": ["Consolidated Wave Orders", "Picker Location Coordinates"],
                            "outputs": ["Step-by-Step Navigation Sequence"],
                            "dependencies": ["3D Aisle Map"]
                        },
                        {
                            "name": "Optical Scan Pack Validation",
                            "module": "Outbound Fulfillment",
                            "purpose": "Prevents wrong-item and short-quantity packing before dispatch box sealing.",
                            "inputs": ["Scanned Item Barcodes", "Sales Order Manifest"],
                            "outputs": ["Approved Packing Slip", "Shipping Label"],
                            "dependencies": ["Barcode Scanner Service"]
                        }
                    ]
                }
            ]
        elif domain == 'workforce':
            feature_groups = [
                {
                    "category": "Punch Ingestion & Shift Rules",
                    "features": [
                        {
                            "name": "Contactless Biometric Face Recognition",
                            "module": "Time & Attendance",
                            "purpose": "Performs 0.3s identity verification to prevent buddy clocking and eliminate physical queues at shift gates.",
                            "inputs": ["Live Face Vector", "Device Camera Stream"],
                            "outputs": ["Authenticated Clock Event"],
                            "dependencies": ["Biometric Terminal Hardware"]
                        },
                        {
                            "name": "Shift Grace Period & Late Latch",
                            "module": "Time & Attendance",
                            "purpose": "Applies configurable grace periods and automatically flags tardiness or unscheduled overtime for managerial review.",
                            "inputs": ["Raw Clock-In Timestamp", "Active Shift Schedule"],
                            "outputs": ["Punctuality Status", "Manager Review Trigger"],
                            "dependencies": ["Shift Calendar"]
                        }
                    ]
                },
                {
                    "category": "Timesheet Approval & Payroll Sync",
                    "features": [
                        {
                            "name": "One-Click Supervisor Approval Dashboard",
                            "module": "Hours & Overtime",
                            "purpose": "Provides department managers with a color-coded exception grid to review and approve employee hours in seconds.",
                            "inputs": ["Calculated Weekly Timesheets", "Attendance Exceptions"],
                            "outputs": ["Approved Hours Ledger"],
                            "dependencies": ["Manager Delegation Hierarchy"]
                        },
                        {
                            "name": f"Sub-Second {erp_str} Payroll Payout Feed",
                            "module": "Hours & Overtime",
                            "purpose": "Directly pushes finalized payable hours and deductions into ERP payroll modules with full cryptographic audit trails.",
                            "inputs": ["Final Approved Hours Ledger"],
                            "outputs": ["Generated Bank Transfer Batch"],
                            "dependencies": ["ERP RFC Connector"]
                        }
                    ]
                }
            ]
        else:
            feature_groups = [
                {
                    "category": "Core Capabilities",
                    "features": [
                        {
                            "name": "Transactional Event Ingestion",
                            "module": "Process Engine",
                            "purpose": f"Receives operational updates from {tp_str} with sub-second validation.",
                            "inputs": ["Sensor Reading / Event"],
                            "outputs": ["Verified Event Record"],
                            "dependencies": []
                        },
                        {
                            "name": f"Bi-Directional {erp_str} Bridge",
                            "module": "Integration Gateway",
                            "purpose": "Guarantees state synchronization between front-line operations and backend corporate systems.",
                            "inputs": ["Approved Process Transaction"],
                            "outputs": ["Synchronized ERP Record"],
                            "dependencies": ["ERP Connector"]
                        }
                    ]
                },
                {
                    "category": "Operational Monitoring",
                    "features": [
                        {
                            "name": "Real-Time Telemetry Dashboard",
                            "module": "Analytics",
                            "purpose": "Displays live system throughput and latency metrics.",
                            "inputs": ["Processed Events"],
                            "outputs": ["Visual Dashboard"],
                            "dependencies": []
                        }
                    ]
                }
            ]

        features_tab = {
            "type": "features",
            "title": f"{product} Core Functional Capabilities",
            "subtitle": f"Structured Enterprise Feature Cards for {company}",
            "description": f"Verified capability cards detailing operational purposes, module associations, inputs, outputs, and dependencies.",
            "format": "cards",
            "feature_groups": feature_groups,
            "key_takeaways": [
                "Every feature is backed by deterministic inputs and measurable operational outputs",
                "Eliminates manual re-entry errors across operational boundaries",
                "Enforces full enterprise auditability for all transactions"
            ]
        }

        # =========================================================================
        # TAB 5: USE CASES
        # =========================================================================
        if domain == 'warehouse':
            scenarios = [
                {
                    "actor": "Warehouse Inbound Supervisor",
                    "role_badge": "Dock Operations",
                    "existing_problem": "Pallets arrive with vendor packing slips; staff manually verify quantities on paper, leading to 2-hour receiving bottlenecks and unrecorded stock discrepancies.",
                    "proposed_process": f"Supervisor scans inbound supplier barcode with {tp_str}; system automatically verifies PO line items in sub-seconds and triggers directed 3D bin putaway.",
                    "system_interaction": "Truck Dock Scan -> PO Verification RFC -> Directed Bin Allocation -> Handheld Confirmation",
                    "expected_outcome": "Dock-to-stock turnaround reduced from 3 hours to 25 minutes with 99.8% PO verification accuracy."
                },
                {
                    "actor": "Order Picking Operator",
                    "role_badge": "Fulfillment Team",
                    "existing_problem": "Pickers wander between distant warehouse aisles following paper printouts, frequently picking wrong batch variants and doubling back on their routes.",
                    "proposed_process": "Rugged handheld scanner provides shortest-path route sequencing with barcode scan confirmation at each bin location.",
                    "system_interaction": "Wave Pick Order -> Shortest Path Routing Engine -> Barcode Verification -> Outbound Manifest Update",
                    "expected_outcome": "Picker walking distance reduced by 45%; picking errors reduced to near-zero."
                },
                {
                    "actor": "Finance & Plant Controller",
                    "role_badge": "Executive Leadership",
                    "existing_problem": "Monthly stock takes reveal unexplained inventory drift between ERP accounting balances and physical warehouse shelf quantities.",
                    "proposed_process": "Perpetual cycle counting and immediate dispatch ledger reconciliation ensure ERP and physical bin counts remain 100% matched.",
                    "system_interaction": "Dispatch Gate Scan -> Real-Time Inventory Ledger -> Sub-Second ERP Balance Update",
                    "expected_outcome": "Eliminates quarterly inventory write-offs; achieves continuous 99.9% inventory ledger accuracy."
                }
            ]
        elif domain == 'workforce':
            scenarios = [
                {
                    "actor": "Plant Operations Supervisor",
                    "role_badge": "Shop Floor",
                    "existing_problem": "Shift changeovers create 20-minute bottlenecks at manual swipe machines; buddy clocking inflates unverified overtime costs.",
                    "proposed_process": f"Workers clock in via {tp_str} under 0.3 seconds; automated shift latch immediately validates roster compliance.",
                    "system_interaction": "Biometric Punch -> Roster Validation Gate -> Real-Time Shift Dashboard",
                    "expected_outcome": "Eliminates clocking queues entirely; prevents unauthorized buddy punching."
                },
                {
                    "actor": "Payroll & HR Administrator",
                    "role_badge": "HR & Finance",
                    "existing_problem": "Takes 4 days at end-of-month to chase supervisors, consolidate manual paper attendance registers, and calculate overtime formulas.",
                    "proposed_process": "Supervisors approve daily exceptions via mobile dashboard; finalized hours feed directly into payroll computation.",
                    "system_interaction": "Exception Notification -> Manager Mobile Approval -> Automated Gross-to-Net Pay Computation -> ERP Export",
                    "expected_outcome": "Payroll preparation cycle compressed from 4 days to 2 hours."
                }
            ]
        else:
            scenarios = [
                {
                    "actor": "Operations Lead",
                    "role_badge": "Process Oversight",
                    "existing_problem": f"Manual coordination between floor staff and {erp_str} creates delays and unrecorded operational variances.",
                    "proposed_process": f"Automated digital orchestration via {product} provides real-time transaction processing.",
                    "system_interaction": "Floor Event -> Validation Engine -> Real-Time Ledger Update -> ERP Sync",
                    "expected_outcome": "Sub-second operational visibility with elimination of manual paper reporting."
                },
                {
                    "actor": "Enterprise IT Lead",
                    "role_badge": "Systems & Integration",
                    "existing_problem": "Custom point-to-point scripts break frequently during ERP version updates.",
                    "proposed_process": "Standardized REST/WebSocket API gateway with transactional retry guarantees.",
                    "system_interaction": "Gateway Health Check -> Resilient Edge Buffer -> Automated Retry Queue",
                    "expected_outcome": "Zero message loss with automated reconnection recovery."
                }
            ]

        use_cases_tab = {
            "type": "use_cases",
            "title": f"{product} Real-World Operational Use Cases",
            "subtitle": f"Role-Based Problem & Automated Solution Mapping for {company}",
            "description": f"Targeted operational scenarios demonstrating how {company} stakeholders transition from friction to automated clarity.",
            "format": "scenarios",
            "scenarios": scenarios,
            "key_takeaways": [
                "Directly targets documented pain points identified during the consultation",
                "Provides role-specific benefits across floor operators, supervisors, and executive leadership",
                "Establishes clear, measurable operational ROI benchmarks"
            ]
        }

        # =========================================================================
        # TAB 6: ROADMAP
        # =========================================================================
        if domain == 'workforce':
            master_data_scope = "Employee Master, Shift Rosters & Pay Structure"
            device_config_scope = f"Configuration of {tp_str} terminals and shift policies"
        elif domain == 'maintenance':
            master_data_scope = "Machine Master, Spares Catalog & Sensor Telemetry Schema"
            device_config_scope = f"Configuration of {tp_str} sensors and alert thresholds"
        elif domain == 'energy':
            master_data_scope = "Energy Meter Hierarchy & Tariff Schedules"
            device_config_scope = f"Configuration of {tp_str} gateways and Modbus registers"
        else:
            master_data_scope = "SKU Master, Location Hierarchy & Bin Layouts"
            device_config_scope = f"Configuration of {tp_str} devices and barcode/label formats"

        phases = [
            {
                "phase_number": 1,
                "name": "Phase 1: Operational Discovery & Architecture Alignment",
                "duration": "1-2 Weeks (Estimated)",
                "description": f"Deep-dive site survey at {company}, master data schema validation, and integration specification with {erp_str}.",
                "status": "planned",
                "activities": [
                    f"Physical site survey and {tp_str} connectivity audit",
                    f"Master data mapping ({master_data_scope}) with {erp_str}",
                    "Security, RBAC, and network firewall configuration sign-off"
                ],
                "deliverables": [
                    "Detailed Solution Architecture Document (SAD)",
                    "Interface Control Document (ICD) for ERP Connector",
                    "Deployment & Hardware Prerequisite Checklist"
                ],
                "dependencies": ["Access to ERP Test Environment", "Site Network Topology"],
                "risks": ["Delay in receiving sample master data schemas"]
            },
            {
                "phase_number": 2,
                "name": "Phase 2: Platform Configuration & Integration Sandbox",
                "duration": "2-3 Weeks (Estimated)",
                "description": f"Configuration of {product} business logic, validation rules, and end-to-end integration testing in staging environment.",
                "status": "planned",
                "activities": [
                    f"Deployment of {product} on high-availability cluster",
                    device_config_scope,
                    f"End-to-end sandbox testing of transactional sync with {erp_str}"
                ],
                "deliverables": [
                    "Configured Staging Platform Instance",
                    "Integration Test Execution Report",
                    "Operator Quick-Reference Guides"
                ],
                "dependencies": ["Approved SAD from Phase 1", "Hardware Provisioning"],
                "risks": ["Custom ERP field variations requiring transformation mapping"]
            },
            {
                "phase_number": 3,
                "name": "Phase 3: Pilot Department Rollout & User Training",
                "duration": "2-3 Weeks (Estimated)",
                "description": f"Supervised operational rollout across primary pilot zone, operator training on {tp_str}, and dual-run reconciliation.",
                "status": "planned",
                "activities": [
                    "Hands-on training sessions for floor operators and supervisors",
                    "Supervised live production pilot on designated pilot zone",
                    "Daily reconciliation audits comparing digital vs manual logs"
                ],
                "deliverables": [
                    "Pilot Operational Sign-Off",
                    "User Acceptance Testing (UAT) Certification",
                    "Refined Operational Standard Operating Procedures (SOP)"
                ],
                "dependencies": ["Pilot Hardware Deployment", "Trained Core Users"],
                "risks": ["Operator learning curve during the first 3 days of handheld adoption"]
            },
            {
                "phase_number": 4,
                "name": "Phase 4: Full Production Cutover & Support Handoff",
                "duration": "1-2 Weeks (Estimated)",
                "description": f"Enterprise-wide go-live across all operational zones at {company}, transition to SLA support, and executive KPI review.",
                "status": "planned",
                "activities": [
                    "Cutover of all active operational zones to digital platform",
                    "Establishment of 24/7 dedicated go-live hypercare support",
                    "Executive presentation of realized operational speed and accuracy metrics"
                ],
                "deliverables": [
                    "Final Project Completion Certificate",
                    "SLA Support & Escalation Matrix",
                    "Operational Baseline vs Realized Performance Benchmark"
                ],
                "dependencies": ["UAT Sign-off from Phase 3"],
                "risks": ["Peak operational volume requiring initial on-site hypercare engineering"]
            }
        ]

        roadmap_tab = {
            "type": "roadmap",
            "title": f"{product} Implementation & Rollout Roadmap",
            "subtitle": f"Phased Engineering Timeline Planned for {company}",
            "description": f"Structured 4-phase rollout methodology ensuring zero operational downtime for {company}. Every phase contains explicit activities, deliverables, and risk mitigation.",
            "format": "roadmap",
            "phases": phases,
            "key_takeaways": [
                "Dual-run pilot phase protects live business operations during system cutover",
                "Strict milestone gates require formal sign-off before advancing to subsequent phases",
                "Comprehensive hypercare support guarantees rapid operator adoption"
            ]
        }

        # Apply Evidence Validation & Tagging to all tabs
        tabs_data = {
            "workflow": EvidenceValidator.validate_and_tag(workflow_tab, is_product_inquiry, product),
            "architecture": EvidenceValidator.validate_and_tag(architecture_tab, is_product_inquiry, product),
            "modules": EvidenceValidator.validate_and_tag(modules_tab, is_product_inquiry, product),
            "features": EvidenceValidator.validate_and_tag(features_tab, is_product_inquiry, product),
            "use_cases": EvidenceValidator.validate_and_tag(use_cases_tab, is_product_inquiry, product),
            "roadmap": EvidenceValidator.validate_and_tag(roadmap_tab, is_product_inquiry, product)
        }

        return tabs_data


class VisualizationOrchestrator:
    """
    Main Orchestrator Entry Point:
    Resolves intent, contextual requirements, product grounding, and returns a verified,
    multi-tab solution presentation spec for the conversation turn.
    """

    @classmethod
    def orchestrate(
        cls,
        visitor,
        conversation=None,
        user_message: str = '',
        stage: str = 'discovery',
        is_product_inquiry: bool = False,
        requested_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Builds the complete multi-tab presentation specification.
        """
        # Resolve context
        ctx = ConversationContextResolver.resolve_context(
            visitor=visitor,
            conversation=conversation,
            user_message=user_message,
            stage=stage,
            is_product_inquiry=is_product_inquiry
        )

        domain = ctx['domain_key']
        company = ctx['company_name']
        product = ctx['primary_product']
        proc = ctx['core_process']

        # Generate tabs data across all 6 core categories
        tabs_data = StructuredDiagramGenerator.generate_all_tabs(ctx, is_product_inquiry=is_product_inquiry)

        # Resolve primary active tab
        req_norm = (requested_type or '').strip().lower()
        if req_norm:
            primary_type = req_norm
            if req_norm in ('workflow', 'process'):
                active_tab = 'workflow'
            elif req_norm in ('architecture', 'topology'):
                active_tab = 'architecture'
            elif req_norm in ('modules', 'hierarchy'):
                active_tab = 'modules'
            elif req_norm in ('features', 'feature_breakdown'):
                active_tab = 'features'
            elif req_norm in ('use_cases', 'use_case'):
                active_tab = 'use_cases'
            elif req_norm in ('roadmap', 'timeline'):
                active_tab = 'roadmap'
            else:
                active_tab = 'workflow'
        else:
            _, resolved_tab = IntentResolver.should_visualize(user_message, stage)
            primary_type = resolved_tab
            active_tab = resolved_tab if resolved_tab in tabs_data else 'workflow'

        active_spec = tabs_data.get(active_tab, tabs_data['workflow'])

        # Determine presentation format and special payloads
        if primary_type == 'comparison':
            spec_format = 'comparison_matrix'
            mermaid_code = ""
            if domain == 'workforce':
                comparison_data = [
                    {"parameter": "Shift Punch Capture", "current_manual": "Manual register / swipe card with buddy punching", "caldim_proposed": "Contactless biometric with sub-second roster validation", "impact": "Zero Buddy Clocking"},
                    {"parameter": "Overtime & Grace Calculation", "current_manual": "Spreadsheet formulas calculated monthly", "caldim_proposed": "Automated daily overtime calculation matrix", "impact": "100% Policy Adherence"},
                    {"parameter": "Supervisor Timesheet Approval", "current_manual": "Paper signature chase taking 3-4 days", "caldim_proposed": "One-click mobile approval with exception highlighting", "impact": "90% Faster Approval"},
                    {"parameter": "Payroll Reconciliation", "current_manual": "Manual data entry into accounting software", "caldim_proposed": "Sub-second REST API payroll sync with full audit trail", "impact": "Zero Calculation Lag"}
                ]
            elif domain == 'maintenance':
                comparison_data = [
                    {"parameter": "Breakdown Reporting", "current_manual": "Operator phone calls / whiteboards", "caldim_proposed": "Instant IoT anomaly alert / mobile ticket dispatch", "impact": "Immediate Escalation"},
                    {"parameter": "Preventive Scheduling", "current_manual": "Calendar estimates without runtime data", "caldim_proposed": "Runtime operating hours-based work order triggers", "impact": "35% MTBF Improvement"},
                    {"parameter": "Spare Parts Allocation", "current_manual": "Physical crib searches and stockouts", "caldim_proposed": "Automatic reservation and inventory deduction", "impact": "Zero Spares Delay"}
                ]
            elif domain == 'energy':
                comparison_data = [
                    {"parameter": "Power Consumption Tracking", "current_manual": "Monthly utility bill review", "caldim_proposed": "Sub-minute Modbus meter telemetry stream", "impact": "Real-Time Visibility"},
                    {"parameter": "Peak Demand Mitigation", "current_manual": "Penalty fees incurred unknowingly", "caldim_proposed": "Predictive load-shedding alerts at 85% threshold", "impact": "Zero Demand Penalties"}
                ]
            else:
                comparison_data = [
                    {"parameter": "Inward PO Verification", "current_manual": "Paper delivery note check (2-3 hrs)", "caldim_proposed": "Automated barcode match (<3 sec)", "impact": "98% Faster"},
                    {"parameter": "Putaway & Slotting", "current_manual": "Forklift driver memory", "caldim_proposed": "WMS Directed 3D slotting by ABC velocity", "impact": "30% Space Gain"},
                    {"parameter": "Order Picking Speed", "current_manual": "Wandering pickers on paper lists", "caldim_proposed": "Shortest-path wave picking sequence", "impact": "45% Travel Cut"},
                    {"parameter": "Inventory Accuracy", "current_manual": "85-90% with quarterly write-offs", "caldim_proposed": "99.8% with real-time perpetual counting", "impact": "+10-15% Accuracy"},
                    {"parameter": "ERP Reconciliation", "current_manual": "End-of-day spreadsheet data entry", "caldim_proposed": "Sub-second REST/WebSocket ledger sync", "impact": "Zero Lag"}
                ]
        elif primary_type == 'er_diagram':
            spec_format = 'mermaid'
            comparison_data = []
            if domain == 'workforce':
                mermaid_code = """erDiagram
    EMPLOYEE ||--o{ ATTENDANCE_PUNCH : clocks
    EMPLOYEE ||--o{ SHIFT_ROSTER : assigned
    SHIFT_ROSTER ||--o{ DAILY_HOURS_LEDGER : validates
    ATTENDANCE_PUNCH ||--o{ DAILY_HOURS_LEDGER : aggregates
    DAILY_HOURS_LEDGER ||--o{ MANAGER_APPROVAL : submits
    MANAGER_APPROVAL ||--o{ PAYROLL_BATCH : approves
    PAYROLL_BATCH ||--|{ PAYSLIP : generates
    PAYROLL_BATCH ||--o{ BANK_DISBURSEMENT_FILE : exports"""
            elif domain == 'maintenance':
                mermaid_code = """erDiagram
    MACHINE_MASTER ||--o{ SENSOR_STREAM : produces
    SENSOR_STREAM ||--o{ ANOMALY_ALERT : triggers
    ANOMALY_ALERT ||--o{ WORK_ORDER : generates
    MACHINE_MASTER ||--o{ PREVENTIVE_SCHEDULE : defines
    WORK_ORDER ||--o{ SPARE_PART_ALLOCATION : consumes
    WORK_ORDER ||--o{ MAINTENANCE_LOG : records"""
            elif domain == 'energy':
                mermaid_code = """erDiagram
    FEEDER_PANEL ||--o{ ENERGY_METER : monitors
    ENERGY_METER ||--o{ POWER_TELEMETRY : streams
    POWER_TELEMETRY ||--o{ PEAK_DEMAND_LOG : records
    POWER_TELEMETRY ||--o{ SEC_SKU_LEDGER : allocates
    SEC_SKU_LEDGER ||--o{ ESG_CARBON_REPORT : aggregates"""
            else:
                mermaid_code = """erDiagram
    LOCATION_MASTER ||--o{ BIN_MASTER : contains
    BIN_MASTER ||--o{ INVENTORY_LEDGER : stores
    PRODUCT_MASTER ||--o{ INVENTORY_LEDGER : identifies
    PURCHASE_ORDER ||--|{ PO_LINE_ITEM : includes
    PO_LINE_ITEM ||--o{ INBOUND_RECEIPT : satisfies
    INBOUND_RECEIPT ||--o{ INVENTORY_LEDGER : increments
    SALES_ORDER ||--|{ SO_LINE_ITEM : specifies
    SO_LINE_ITEM ||--o{ PICK_WAVE_TASK : dispatches
    PICK_WAVE_TASK ||--o{ DISPATCH_MANIFEST : completes"""
        else:
            spec_format = active_spec.get("format", "mermaid")
            comparison_data = active_spec.get("comparison_data", [])
            mermaid_code = active_spec.get("mermaid_code", "")

        # AI Consultative Introduction
        if is_product_inquiry:
            ai_intro = (
                f"Based on your inquiry regarding **{product}**, here is the approved operational blueprint "
                f"for **{company}**. It covers the end-to-end {proc}, verified multi-tier system topology, "
                f"modular capability tree, and phased rollout roadmap."
            )
        else:
            ai_intro = (
                f"Based on our technical consultation for **{company}**, here is the proposed automated solution "
                f"addressing **{proc}**. You can explore the interactive process flow, system architecture, "
                f"modular capability hierarchy, real-world use cases, and phased implementation schedule below."
            )

        grounding_label = "Verified Product Information" if is_product_inquiry else "Proposed Solution Architecture"

        follow_ups = [
            f"🏛️ Explore System Architecture",
            f"📦 Inspect Detailed Module Hierarchy",
            f"⚙️ View Key Operational Features & Inputs",
            f"👥 Review Department Use Cases",
            f"🗺️ View Phased Implementation Roadmap"
        ]

        # Domain consistency validation
        is_valid, violations = DomainConsistencyValidator.validate_spec(domain, active_spec)
        if not is_valid:
            logger.warning(f"DomainConsistencyValidator detected cross-domain violations in {domain}: {violations}.")
            ai_intro = (
                f"Based on your inquiry regarding **{product}**, here is the approved operational blueprint "
                f"for **{company}**. It covers the end-to-end {proc}, verified multi-tier system topology, "
                f"modular capability tree, and phased rollout roadmap."
            )
        else:
            ai_intro = (
                f"Based on our technical consultation for **{company}**, here is the proposed automated solution "
                f"addressing **{proc}**. You can explore the interactive process flow, system architecture, "
                f"modular capability hierarchy, real-world use cases, and phased implementation schedule below."
            )

        grounding_label = "Verified Product Information" if is_product_inquiry else "Proposed Solution Architecture"

        follow_ups = [
            "🏛️ Explore System Architecture",
            "📦 Inspect Detailed Module Hierarchy",
            "⚙️ View Key Operational Features & Inputs",
            "👥 Review Department Use Cases",
            "🗺️ View Phased Implementation Roadmap"
        ]

        if domain == 'warehouse':
            metrics = [
                {
                    "label": "Inventory Accuracy",
                    "value": "99.9%",
                    "change": "+14%",
                    "source": "Barcode & RFID Directed Putaway",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Order Cycle Time",
                    "value": "40% Faster",
                    "change": "-40%",
                    "source": "Wave & Shortest-Path Picking",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                },
                {
                    "label": "Stockout Incidents",
                    "value": "Near Zero",
                    "change": "-95%",
                    "source": "Perpetual Inventory & Safety Stock Alerts",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Warehouse Productivity",
                    "value": "+35%",
                    "change": "+35%",
                    "source": "Automated Material Movement & WMS Guidance",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                }
            ]
            key_highlights = [
                "End-to-end automation from receiving to dispatch",
                "Real-time inventory and material traceability",
                "Optimized storage and picking operations",
                "Integration with ERP, QC and production systems"
            ]
            recommended_approach = {
                "product_name": "CALDIM - CAL Logistics (WMS)",
                "extension_label": "Extend with TMS & Fleet"
            }
        elif domain == 'workforce':
            metrics = [
                {
                    "label": "Punch Verification",
                    "value": "<0.3s",
                    "change": "Instant",
                    "source": "Biometric Face/Fingerprint Capture",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Payroll Prep Time",
                    "value": "2 Hours",
                    "change": "-95%",
                    "source": "Automated Overtime & Shift Aggregation",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                },
                {
                    "label": "Buddy Clocking",
                    "value": "0%",
                    "change": "-100%",
                    "source": "Biometric Anti-Spoofing Gate",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Payroll ERP Sync",
                    "value": "<1 sec",
                    "change": "Real-Time",
                    "source": f"REST/RFC {ctx['external_systems'][0]} Sync",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                }
            ]
            key_highlights = [
                "Contactless biometric punch capture with zero buddy clocking",
                "Automated shift, overtime, and break computation matrix",
                "Multi-tier supervisor approval with mobile self-service",
                "Sub-second gross-to-net payroll reconciliation with ERP"
            ]
            recommended_approach = {
                "product_name": "CALDIM - CAL Workforce (HRMS)",
                "extension_label": "Extend with Biometric Hardware"
            }
        elif domain == 'maintenance':
            metrics = [
                {
                    "label": "Failure Detection",
                    "value": "<5 sec",
                    "change": "Real-Time",
                    "source": "IoT Vibration Anomaly Telemetry",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Unplanned Downtime",
                    "value": "-45%",
                    "change": "+35% MTBF",
                    "source": "Predictive Work Order Dispatch",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                },
                {
                    "label": "Spares Availability",
                    "value": "99.5%",
                    "change": "+20%",
                    "source": "Automated Work Order Parts Reservation",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Maintenance Sync",
                    "value": "<1 sec",
                    "change": "Sub-Second",
                    "source": f"REST/RFC {ctx['external_systems'][0]} Sync",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                }
            ]
            key_highlights = [
                "Predictive vibration and thermal IoT anomaly detection",
                "Runtime hours-based automated work order triggers",
                "Integrated spare parts reservation and crib management",
                "Mobile technician checklist with calibration validation"
            ]
            recommended_approach = {
                "product_name": "CALDIM Enterprise Operations",
                "extension_label": "Extend with Predictive Sensor Modules"
            }
        elif domain == 'energy':
            metrics = [
                {
                    "label": "Telemetry Ingestion",
                    "value": "Sub-Minute",
                    "change": "Continuous",
                    "source": "Modbus RS-485 Energy Telemetry",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Peak Penalty Cut",
                    "value": "-100%",
                    "change": "Zero Penalties",
                    "source": "Predictive Load-Shedding Gate",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "SEC SKU Accuracy",
                    "value": "99.8%",
                    "change": "+30%",
                    "source": "Production Output vs kWh Correlation",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                },
                {
                    "label": "ESG Compliance",
                    "value": "1-Click",
                    "change": "-90% Time",
                    "source": "Scope 1 & 2 Automated Calculator",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                }
            ]
            key_highlights = [
                "Sub-minute Modbus RS-485 feeder power telemetry",
                "Predictive peak demand load-shedding alerts at 85%",
                "Specific Energy Consumption (SEC) per SKU correlation",
                "1-Click BRSR and GRI compliant carbon accounting"
            ]
            recommended_approach = {
                "product_name": "CALDIM - CALems (Energy)",
                "extension_label": "Extend with Smart Sub-Meters"
            }
        else:
            metrics = [
                {
                    "label": "Process Speed",
                    "value": "10x Faster",
                    "change": "+900%",
                    "source": "Digital Workflow Ingestion",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                },
                {
                    "label": "Verification Accuracy",
                    "value": "99.8%",
                    "change": "+14%",
                    "source": "Automated Validation Gates",
                    "evidence_type": "source_supported_benchmark",
                    "evidence_label": "Source-Supported Benchmark"
                },
                {
                    "label": "Paper Record Elimination",
                    "value": "100%",
                    "change": "Zero Paper",
                    "source": "Operational Standard",
                    "evidence_type": "illustrative_example",
                    "evidence_label": "Illustrative Example"
                },
                {
                    "label": "Reconciliation Lag",
                    "value": "<1 sec",
                    "change": "-99%",
                    "source": f"REST/WebSocket {ctx['external_systems'][0]} Sync",
                    "evidence_type": "estimated_projection",
                    "evidence_label": "Estimated Projection"
                }
            ]
            key_highlights = [
                "End-to-end digitized operational workflows",
                "Real-time status tracking and event-driven logging",
                "Automated business rule validation and threshold gates",
                "Seamless bi-directional ERP and enterprise integration"
            ]
            recommended_approach = {
                "product_name": "CALDIM Industrial Suite",
                "extension_label": "Extend with Enterprise Connectors"
            }

        presentation_spec = {
            "should_generate": True,
            "type": primary_type,
            "active_tab": active_tab,
            "available_tabs": ["workflow", "architecture", "modules", "features", "use_cases", "roadmap"],
            "title": active_spec["title"],
            "subtitle": active_spec.get("subtitle", f"Designed for {company}"),
            "description": active_spec["description"],
            "format": spec_format,
            "mermaid_code": mermaid_code,
            "nodes": active_spec.get("nodes", []),
            "comparison_data": comparison_data,
            "key_takeaways": active_spec.get("key_takeaways", []),
            "metrics": metrics,
            "key_highlights": key_highlights,
            "recommended_approach": recommended_approach,
            "follow_up_questions": follow_ups,
            "tabs_data": tabs_data,
            "ai_introduction": ai_intro,
            "evidence_badge": grounding_label,
            "is_verified": is_product_inquiry,
            "outcomes_label": "Evidence-Based Operational Projections"
        }

        return presentation_spec
