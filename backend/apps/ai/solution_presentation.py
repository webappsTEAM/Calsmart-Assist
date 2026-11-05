"""
CALDIM IntelliSolve AI — Solution Presentation Engine
Generates dynamic, grounded, multi-tab enterprise visual solution presentations:
- Workflow (flowchart with operations and conditions)
- Architecture (layered topology: User Apps -> Platform -> Business Modules -> Integration -> External Systems)
- Modules (hierarchical enterprise tree with expandable pillars and submodules)
- Features (structured capability cards with inputs, outputs, dependencies)
- Use Cases (real business scenarios with actors, root problems, and outcomes)
- Roadmap (phased implementation timeline with deliverables and milestones)
"""

import re
from typing import Dict, Any, List, Optional


def build_solution_presentation(domain: str, visual_type: str, visitor, conversation=None) -> Dict[str, Any]:
    """
    Constructs a rich, grounded, multi-tab solution presentation spec.
    Preserves backwards compatibility with single visual_representation consumers
    while delivering complete tabbed data for Workflow, Architecture, Modules,
    Features, Use Cases, and Roadmap.
    """
    domain = (domain or 'warehouse').lower()
    v_type_raw = (visual_type or 'workflow').lower()
    company_name = getattr(visitor, 'company_name', 'Your Enterprise') or 'Your Enterprise'
    visitor_name = getattr(visitor, 'full_name', 'Consulting Partner') or 'Consulting Partner'

    # Determine domain category
    if any(k in domain for k in ['warehouse', 'inventory', 'stock', 'logistics', 'wms', 'spare', 'order', 'bin']):
        domain_key = 'warehouse'
    elif any(k in domain for k in ['workforce', 'payroll', 'hour', 'attendance', 'shift', 'employee', 'biometric']):
        domain_key = 'workforce'
    elif any(k in domain for k in ['maintenance', 'machine', 'breakdown', 'asset', 'iot', 'sensor', 'preventive', 'caltrack']):
        domain_key = 'maintenance'
    elif any(k in domain for k in ['energy', 'ems', 'power', 'kwh', 'carbon', 'sustainability', 'calems', 'meter']):
        domain_key = 'energy'
    else:
        domain_key = 'integration'

    # Map requested visual_type to primary tab
    if any(k in v_type_raw for k in ['work', 'process', 'flow']):
        active_tab = 'workflow'
    elif any(k in v_type_raw for k in ['arch', 'system', 'infra']):
        active_tab = 'architecture'
    elif any(k in v_type_raw for k in ['feat', 'capab']):
        active_tab = 'features'
    elif any(k in v_type_raw for k in ['modul', 'hierarch', 'tree', 'pillar']):
        active_tab = 'modules'
    elif any(k in v_type_raw for k in ['use', 'actor', 'scenario', 'role']):
        active_tab = 'use_cases'
    elif any(k in v_type_raw for k in ['road', 'time', 'milestone', 'plan']):
        active_tab = 'roadmap'
    elif any(k in v_type_raw for k in ['comp', 'vs', 'differ', 'manual']):
        active_tab = 'workflow'
    elif any(k in v_type_raw for k in ['er', 'erd', 'schema', 'entity', 'database']):
        active_tab = 'architecture'
    else:
        active_tab = 'workflow'

    # 1. WAREHOUSE & LOGISTICS DOMAIN (CAL Logistics)
    if domain_key == 'warehouse':
        tabs_data = {
            "workflow": {
                "type": "workflow",
                "title": "End-to-End Warehouse Inventory Tracking Workflow",
                "subtitle": "Automated Barcode/RFID Flow from Goods Receipt to Dispatch",
                "description": f"Engineered for {company_name}: coordinates inward receiving, QC inspection, directed bin putaway, wave picking, and outbound dispatch with sub-second ERP synchronization.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph Inbound ["1. Inbound & Receiving"]
    A["Goods Receipt at Dock Bay"] --> B["Automated PO Verification"]
    B --> C["Barcode / RFID Pallet Tagging"]
    C --> D{"QC Inspection Gate"}
    D -- Pass --> E["WMS Directed Putaway"]
    D -- Fail --> Q["Quarantine Hold Area"]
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
    M --> N["Sub-Second ERP Sync (SAP/Tally)"]
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style E fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style K fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style N fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49
  style Q fill:#FDF3F2,stroke:#F1B5B2,stroke-width:2px,color:#B91C1C""",
                "nodes": [
                    {"id": "A", "label": "Goods Receipt at Dock Bay", "operation": "Truck check-in and pallet unloading", "inputs": ["Advance Shipping Notice (ASN)", "Carrier Waybill"], "outputs": ["Staged Pallet Queue"]},
                    {"id": "B", "label": "Automated PO Verification", "operation": "3-way matching against ERP PO", "inputs": ["ERP PO JSON/RFC", "Supplier Barcode"], "outputs": ["Verified GRN", "Discrepancy Flags"]},
                    {"id": "C", "label": "Barcode / RFID Tagging", "operation": "GS1-128 serialized pallet and bin labeling", "inputs": ["SKU Master", "Batch/Expiry Data"], "outputs": ["Serialized Barcode / RFID Tag"]},
                    {"id": "D", "label": "QC Inspection Gate", "condition": "AQL Sampling Check", "operation": "Quality validation & quarantine segregation", "inputs": ["Inspection Checklist"], "outputs": ["Released Stock or Quarantine Hold"]},
                    {"id": "E", "label": "WMS Directed Putaway", "operation": "3D coordinate slotting by ABC turnover & velocity", "inputs": ["Pallet Dimensions", "Bin Occupancy"], "outputs": ["Directed Bin Destination"]},
                    {"id": "J", "label": "Shortest-Path Wave Picking", "operation": "Dijkstra-optimized picker routing across aisles", "inputs": ["Customer Orders", "Picker Handheld ID"], "outputs": ["Pick Confirmation Scans"]},
                    {"id": "N", "label": "Sub-Second ERP Sync", "operation": "REST/WebSocket ledger balance reconciliation", "inputs": ["Dispatch Manifest"], "outputs": ["Updated SAP/Tally Stock Ledger"]}
                ],
                "key_takeaways": [
                    "Replaces manual ledger registers with rugged Android/iOS barcode scanners",
                    "Directs forklift and pick staff along optimized paths to reduce travel time by 45%",
                    "Instantly updates central ERP inventory balances upon outbound dispatch scan"
                ]
            },
            "architecture": {
                "type": "architecture",
                "title": "CAL Logistics Industrial Multi-Tier System Architecture",
                "subtitle": "Edge Devices, Local Buffer, Core Platform, and ERP Integration Pipeline",
                "description": f"Enterprise architecture connecting shop-floor edge scanners, local SQLite buffer, high-performance WMS services, and external ERP systems for {company_name}.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph UserApps ["1. User & Operator Applications"]
    U1["Rugged Android/iOS Handheld Scanners"]
    U2["Forklift Mounted Touch Terminals"]
    U3["Web Executive Control Tower & 3D Twin"]
    U4["Driver Mobile e-POD & Fleet App"]
  end
  subgraph Platform ["2. Application Platform & Services"]
    P1["FastAPI High-Throughput Service Mesh"]
    P2["PostgreSQL Central Warehouse Ledger"]
    P3["Redis Pub/Sub & Job Queue"]
    P4["Spatial 3D Digital Twin Engine"]
  end
  subgraph Modules ["3. Business Execution Modules"]
    M1["Inbound & ASN Verification Engine"]
    M2["Dynamic 3D Putaway & Slotting Matrix"]
    M3["Wave & Batch Pick Optimization Service"]
    M4["Dispatch, Fleet & Route Engine"]
  end
  subgraph Integration ["4. Secure Integration Layer"]
    I1["Bi-Directional REST & WebSocket Gateway"]
    I2["Store-and-Forward Offline Sync Buffer"]
    I3["Gov e-Way Bill & e-Invoice Connector"]
  end
  subgraph External ["5. External Enterprise Systems"]
    E1["SAP S/4HANA / Tally ERP / Oracle"]
    E2["Fleet GPS & Vehicle Telematics Gateways"]
    E3["Zebra Industrial Thermal Printers"]
  end
  UserApps --> Integration
  Integration --> Platform
  Platform --> Modules
  Integration --> External
  style UserApps fill:#FBFBFA,stroke:#DDE2DE,stroke-width:1px
  style Platform fill:#E8F2F0,stroke:#126D65,stroke-width:2px
  style Modules fill:#E8F2F0,stroke:#126D65,stroke-width:2px
  style Integration fill:#DDF0ED,stroke:#104E49,stroke-width:1px
  style External fill:#F7F7F4,stroke:#C2DCD7,stroke-width:1px""",
                "layers": [
                    {"name": "1. User Applications", "badge": "Operator Touchpoints", "items": ["Rugged Android/iOS Handheld Scanners", "Forklift Mounted Touch Terminals", "Web Executive Control Tower (3D Twin)", "Driver Mobile e-POD & Fleet App"]},
                    {"name": "2. Application Platform", "badge": "Core Engine", "items": ["FastAPI High-Throughput Service Mesh", "PostgreSQL Central Warehouse Ledger", "Redis Event Bus & Worker Pool", "3D Digital Twin Spatial Engine"]},
                    {"name": "3. Business Modules", "badge": "Execution Suite", "items": ["Inbound & ASN Verification Engine", "Dynamic 3D Putaway & Slotting Matrix", "Wave & Batch Pick Optimization Service", "Dispatch, Fleet & Route Engine"]},
                    {"name": "4. Integration Layer", "badge": "Enterprise Bridges", "items": ["Bi-Directional REST & WebSocket Gateway", "Store-and-Forward Offline Sync Buffer (SQLite)", "Gov e-Way Bill & GST Gateway"]},
                    {"name": "5. External Systems", "badge": "Connected Infrastructure", "items": ["SAP S/4HANA / Tally Prime / Dynamics 365", "Fleet GPS Telematics & ODB-II Trackers", "Zebra & Honeywell Thermal Label Printers"]}
                ],
                "key_takeaways": [
                    "Store-and-forward architecture preserves data integrity even during full plant network outages",
                    "Sub-second sync between handheld scanners and central PostgreSQL warehouse ledger",
                    "Secure token-authenticated REST/WebSocket bridges to enterprise ERP instances"
                ]
            },
            "modules": {
                "type": "modules",
                "title": "CAL Logistics Enterprise Module Hierarchy",
                "subtitle": "4 Approved Pillars & Complete Sub-Capability Tree",
                "description": "Comprehensive functional structure of CAL Logistics verified against approved technical specifications.",
                "format": "tree",
                "pillars": [
                    {
                        "id": "wms",
                        "name": "Warehouse Management (WMS Core)",
                        "badge": "Core Operations",
                        "description": "Physical warehouse execution, 3D digital twin space modeling, and inventory tracking.",
                        "submodules": [
                            {"name": "Warehouse & Location Master", "details": "3D coordinate taxonomy for zones, aisles, racks, tiers, and bins."},
                            {"name": "Product & Material Master", "details": "SKU catalog, UOM conversions, lot/batch tracking, and shelf-life expiry rules."},
                            {"name": "Inbound Operations", "details": "PO validation, advance shipping notice (ASN) matching, and dock appointment scheduling."},
                            {"name": "Inventory Management", "details": "Real-time stock balance, cycle counting schedules, and reorder point alerts."},
                            {"name": "Handling Units & Packing", "details": "Palletization, SSCC container tagging, cartonization, and barcode label printing."},
                            {"name": "Warehouse Execution & Picking", "details": "Wave/batch picking algorithms, shortest-path guidance, and pick-to-light support."},
                            {"name": "Dock & Yard Management", "details": "Trailer check-in, bay assignment, and cross-docking dispatch workflows."},
                            {"name": "Physical Inventory & Cycle Counting", "details": "ABC cycle counting without plant shutdowns; automated discrepancy reporting."},
                            {"name": "Returns Management (RMA)", "details": "Customer return intake, quarantine disposition, and vendor return tracking."}
                        ]
                    },
                    {
                        "id": "tms",
                        "name": "Transportation & Fleet (TMS)",
                        "badge": "Logistics & Dispatch",
                        "description": "Freight consolidation, route sequencing, vehicle dispatch, and electronic proof of delivery.",
                        "submodules": [
                            {"name": "Vehicle & Driver Management", "details": "Driver compliance, vehicle fitness documents, and maintenance tracking."},
                            {"name": "Route Planning & Optimization", "details": "Multi-stop dynamic route sequencing minimizing fuel consumption and transit delay."},
                            {"name": "GPS & Fleet Tracking", "details": "Real-time telematics, geofence breach alarms, and live customer ETA sharing."},
                            {"name": "Shipment Management", "details": "Consignment tracking, automated manifest generation, and digital e-Way bills."},
                            {"name": "Dispatch Execution", "details": "Automated gate pass generation, loading slip verification, and mobile e-POD capture."}
                        ]
                    },
                    {
                        "id": "quality",
                        "name": "Quality & Operations",
                        "badge": "Compliance & Safety",
                        "description": "In-line quality gates, workforce allocation, and real-time control tower telemetry.",
                        "submodules": [
                            {"name": "Quality Control & Inspection", "details": "AQL sampling tables, visual defect logging, and automated quarantine holds."},
                            {"name": "Labor & Resource Management", "details": "Shift productivity tracking, task allocation, and picker performance telemetry."},
                            {"name": "Control Tower & Alerts", "details": "Real-time bottleneck alerts, SLA breach warnings, and executive KPI feeds."}
                        ]
                    },
                    {
                        "id": "foundation",
                        "name": "Enterprise Foundation",
                        "badge": "Platform & Security",
                        "description": "Enterprise security, billing, partner portals, and immutable audit logs.",
                        "submodules": [
                            {"name": "Business Partner & Customer Management", "details": "Customer and vendor master directories, SLA contracts, and credit terms."},
                            {"name": "User Access & Security", "details": "Granular Role-Based Access Control (RBAC), multi-tenant isolation, and MFA."},
                            {"name": "Billing & Invoicing", "details": "Storage rate cards, handling charge calculators, and automated invoice triggers."},
                            {"name": "System Audit Trail", "details": "Immutable ledger recording every handheld scanner transaction with user and timestamp."}
                        ]
                    }
                ],
                "key_takeaways": [
                    "Unified single-engine codebase integrates WMS and TMS without custom middleware",
                    "Modular structure allows phasing WMS Core first, followed by TMS and Fleet tracking",
                    "Granular RBAC ensures shop-floor pickers see simple screens while managers access executive KPIs"
                ]
            },
            "features": {
                "type": "features",
                "title": "CAL Logistics Structured Capability Breakdown",
                "subtitle": "Functional Purpose, Inputs, Outputs, and Dependencies",
                "description": f"Verified capabilities designed for high-throughput discrete manufacturing and distribution at {company_name}.",
                "format": "cards",
                "feature_groups": [
                    {
                        "category": "Inbound & Receipting",
                        "features": [
                            {
                                "name": "Automated PO Verification",
                                "purpose": "Validates incoming shipments against ERP Purchase Orders at unloading dock.",
                                "module": "WMS - Inbound Operations",
                                "inputs": ["ERP PO JSON/RFC", "Supplier Packing Slip Barcode"],
                                "outputs": ["Goods Receipt Note (GRN)", "Discrepancy Report"],
                                "dependencies": ["ERP Connector"]
                            },
                            {
                                "name": "Barcode & RFID Tag Engine",
                                "purpose": "Generates serialized GS1-128 / RFID labels for pallets, bins, and cartons.",
                                "module": "WMS - Handling Units",
                                "inputs": ["GRN Line Items", "Batch/Lot Expiry Data"],
                                "outputs": ["ZPL Commands to Zebra Printers", "SSCC Pallet Identity"],
                                "dependencies": ["Location Master"]
                            },
                            {
                                "name": "QC Quarantine Gate",
                                "purpose": "Enforces mandatory inspection holds before stock can be released to active bins.",
                                "module": "Quality & Operations",
                                "inputs": ["Sample Lot Scans", "Inspection Checklist"],
                                "outputs": ["QC Release Signoff", "Rejection RTV Slip"],
                                "dependencies": ["Product Master"]
                            }
                        ]
                    },
                    {
                        "category": "Storage & Inventory Control",
                        "features": [
                            {
                                "name": "Directed Putaway Algorithm",
                                "purpose": "Calculates optimal 3D bin coordinate based on ABC velocity, weight, and volume.",
                                "module": "WMS - Putaway",
                                "inputs": ["Pallet SKU", "Dimensions", "Warehouse Zone Status"],
                                "outputs": ["Directed Putaway Instruction on Handheld"],
                                "dependencies": ["3D Location Taxonomy"]
                            },
                            {
                                "name": "Continuous Cycle Counting",
                                "purpose": "Executes continuous inventory counts on high-velocity SKUs without plant shutdowns.",
                                "module": "WMS - Inventory Control",
                                "inputs": ["ABC Cycle Schedule", "Variance Threshold Triggers"],
                                "outputs": ["Count Discrepancy Log", "Adjusted ERP Book Balance"],
                                "dependencies": ["Audit Trail"]
                            }
                        ]
                    },
                    {
                        "category": "Fulfillment & Dispatch",
                        "features": [
                            {
                                "name": "Shortest-Path Wave Picking",
                                "purpose": "Groups customer orders into waves and routes pickers along Dijkstra-optimized paths.",
                                "module": "WMS - Execution",
                                "inputs": ["Pending Orders", "Picker Handheld ID"],
                                "outputs": ["Sequential Pick Task List", "Pick Confirmation Scans"],
                                "dependencies": ["Location Coordinates"]
                            },
                            {
                                "name": "Automated Gate Pass & e-Way Bill",
                                "purpose": "Generates tamper-proof dispatch gate manifests and syncs e-Way bill data with government portal.",
                                "module": "TMS - Dispatch Execution",
                                "inputs": ["Verified Pick Manifest", "Truck & Driver ID"],
                                "outputs": ["QR-Coded Gate Pass PDF", "ERP Invoice Trigger"],
                                "dependencies": ["Vehicle Master", "ERP Bridge"]
                            }
                        ]
                    }
                ],
                "key_takeaways": [
                    "Pre-built integration eliminates custom API middleware development costs",
                    "Directed putaway prevents bin overfilling and minimizes forklift travel distance",
                    "Automated gate pass prevents unauthorized truck departures from warehouse yard"
                ]
            },
            "use_cases": {
                "type": "use_cases",
                "title": "Real-World Industrial Use Cases & Scenarios",
                "subtitle": "Actor Journeys, Root Problems, and Verified Outcomes",
                "description": f"Operational interaction scenarios tailored for shop-floor and supervisory teams at {company_name}.",
                "format": "scenarios",
                "scenarios": [
                    {
                        "actor": "Dock Receiving Clerk",
                        "role_badge": "Warehouse Inbound",
                        "existing_problem": "Takes 3 to 5 hours to manually cross-check paper supplier challans against ERP POs, causing truck congestion at warehouse docks.",
                        "proposed_process": "Clerk scans supplier barcode using rugged handheld terminal; system instantly verifies PO lines, flags discrepancies, and auto-generates pallet barcode tags.",
                        "system_interaction": "Handheld Barcode Scanner → Offline Buffer → Inbound Validation API → Mobile Label Printer",
                        "expected_outcome": "Dock-to-stock turnaround reduced from 5 hours to 45 minutes with 100% PO matching accuracy."
                    },
                    {
                        "actor": "Forklift Operator / Picker",
                        "role_badge": "Material Handling",
                        "existing_problem": "Spends up to 25 minutes per order wandering warehouse aisles searching for items placed in undocumented or wrong racks.",
                        "proposed_process": "Forklift tablet displays visual step-by-step pick sequence with exact aisle, rack tier, and bin coordinate, requiring scan confirmation before proceeding.",
                        "system_interaction": "Forklift Android Tablet → Shortest-Path Navigation Engine → Barcode Scanner → WMS Inventory Ledger",
                        "expected_outcome": "Order fulfillment time reduced by 65%; eliminates misplaced inventory and picker search delays."
                    },
                    {
                        "actor": "Plant Operations Head / Dispatch Manager",
                        "role_badge": "Executive Control",
                        "existing_problem": "Lacks real-time visibility into order fulfillment status; only discovers stock shortages at the end of the shift.",
                        "proposed_process": "Live Control Tower dashboard surfaces real-time picker velocity, bay turnaround times, stockout risk alerts, and automated gate clearance.",
                        "system_interaction": "Web Control Tower Dashboard → WebSocket Telemetry Stream → Alert Notification Daemon",
                        "expected_outcome": "100% live operational visibility across shifts; SLA breaches and dispatch delays caught proactively."
                    }
                ],
                "key_takeaways": [
                    "High-contrast, large touch targets designed specifically for forklift operators wearing work gloves",
                    "Real-time discrepancy alerts prevent loading errors before delivery trucks depart",
                    "Executive visibility across multiple warehouses on a single unified dashboard"
                ]
            },
            "roadmap": {
                "type": "roadmap",
                "title": "CAL Logistics Phased Rollout Roadmap",
                "subtitle": "4-Stage Implementation Plan (10 Weeks to Production Go-Live)",
                "description": f"Structured implementation roadmap designed for {company_name} ensuring zero operational downtime during rollout.",
                "format": "roadmap",
                "mermaid_code": """flowchart LR
  P1["Phase 1: Operational Audit<br/><b>Weeks 1-2</b><br/>Layout, bin coding & PO flow"] --> P2["Phase 2: Solution Design<br/><b>Weeks 3-4</b><br/>Hardware specs & ERP mapping"]
  P2 --> P3["Phase 3: Pilot Aisle Rollout<br/><b>Weeks 5-8</b><br/>Scanner pilot & staff training"]
  P3 --> P4["Phase 4: Full Go-Live<br/><b>Weeks 9-10</b><br/>Plant-wide rollout & SLA signoff"]
  style P1 fill:#F0F4F2,stroke:#68716D,stroke-width:2px,color:#191D1B
  style P2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P4 fill:#126D65,stroke:#104E49,stroke-width:2px,color:#ffffff""",
                "phases": [
                    {
                        "phase_number": 1,
                        "name": "Operational Assessment & Audit",
                        "duration": "Weeks 1 - 2",
                        "status": "upcoming",
                        "description": "Physical warehouse layout audit, bin coordinate taxonomy definition, and PO process mapping.",
                        "activities": [
                            "Aisle, rack, and bin physical measurement & labeling plan",
                            "SKU master data catalog cleansing & barcode standard definition",
                            "Network coverage assessment for Wi-Fi and 4G shop-floor connectivity"
                        ],
                        "deliverables": [
                            "3D Warehouse Location Matrix",
                            "Hardware & Scanner Procurement Spec",
                            "Integration Architecture Blueprint"
                        ],
                        "dependencies": ["Client floor access & ERP data sample"]
                    },
                    {
                        "phase_number": 2,
                        "name": "System Configuration & Architecture Design",
                        "duration": "Weeks 3 - 4",
                        "status": "upcoming",
                        "description": "WMS platform setup, ERP integration bridge development, and handheld terminal staging.",
                        "activities": [
                            "Instance provisioning and database schema initialization",
                            "ERP bidirectional sync adapter build (SAP / Tally / Custom)",
                            "Configuration of directed putaway rules and ABC cycle counting schedules"
                        ],
                        "deliverables": [
                            "Staged Handheld Terminals with CAL Mobile App",
                            "Validated ERP Sync API Sandbox",
                            "Operator Quick-Reference Guides"
                        ],
                        "dependencies": ["Phase 1 Location Matrix signoff"]
                    },
                    {
                        "phase_number": 3,
                        "name": "Single-Aisle Pilot Rollout & Training",
                        "duration": "Weeks 5 - 8",
                        "status": "upcoming",
                        "description": "Live sandboxed pilot in 1 warehouse zone running in parallel with legacy operations.",
                        "activities": [
                            "Supervised putaway and picking runs with 4 floor operators",
                            "Edge offline store-and-forward survivability verification",
                            "Supervisor training on control tower and discrepancy overrides"
                        ],
                        "deliverables": [
                            "Pilot Verification & Performance Benchmark Report",
                            "Operator Competency Signoff",
                            "Tuned Putaway & Wave Pick Algorithms"
                        ],
                        "dependencies": ["Phase 2 Hardware staging"]
                    },
                    {
                        "phase_number": 4,
                        "name": "Full Plant Go-Live & Post-Launch Review",
                        "duration": "Weeks 9 - 10",
                        "status": "upcoming",
                        "description": "Facility-wide production cutover with 24/7 hypercare and SLA performance review.",
                        "activities": [
                            "Final physical inventory balance cutover",
                            "All warehouse docks and aisles activated on digital WMS",
                            "Executive SLA handover and ongoing maintenance schedule"
                        ],
                        "deliverables": [
                            "Production Go-Live Certificate",
                            "24/7 Support Escalation Matrix",
                            "First 30-Day Operational KPI Scorecard"
                        ],
                        "dependencies": ["Phase 3 Pilot Benchmark Approval"]
                    }
                ],
                "key_takeaways": [
                    "Phase 1 audits existing bin labeling and physical workflow constraints",
                    "Phase 3 runs a sandboxed pilot in 1 warehouse aisle while legacy processes continue",
                    "Phase 4 ensures full team readiness with on-floor training and supervisor signoff"
                ]
            }
        }

        metrics = [
            {"label": "Dock-to-Stock Turnaround", "value": "45 mins", "change": "-62%", "source": "CAL Logistics Deployment Benchmark"},
            {"label": "Pick Accuracy Rate", "value": "99.8%", "change": "+14%", "source": "Field Implementation Data"},
            {"label": "Inventory Discrepancy", "value": "Near Zero", "change": "-95%", "source": "Customer Audit Logs"},
            {"label": "Fulfillment Speed", "value": "+65%", "change": "Faster", "source": "Time-Motion Study"}
        ]

        follow_up_questions = [
            "📐 Visualize Workflow",
            "🏛️ System Architecture",
            "🌳 Explore Modules Hierarchy",
            "📦 View Features Breakdown",
            "👥 Inspect Use Cases",
            "🗺️ Implementation Roadmap"
        ]

        ai_introduction = (
            f"Based on your operational requirements for **{company_name}**, here is an interactive enterprise solution presentation "
            f"covering the recommended CAL Logistics implementation across workflow, system architecture, modular hierarchy, capability breakdown, "
            f"real-world use cases, and implementation roadmap."
        )

    # 2. WORKFORCE & PAYROLL DOMAIN
    elif domain_key == 'workforce':
        tabs_data = {
            "workflow": {
                "type": "workflow",
                "title": "Automated Workforce Attendance & Payroll Workflow",
                "subtitle": "From Biometric Edge Capture to Statutory Compliance & Disbursement",
                "description": f"Closed-loop workforce time management workflow for {company_name} handling multi-shift allocation, automated overtime computation, and direct bank disbursement.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph EdgeCapture ["1. Attendance Capture"]
    A["Biometric Fingerprint / Facial Kiosk"] --> B["Offline Punch Buffer DB"]
    B --> C["Real-Time Shift Allocation"]
  end
  subgraph RulesEngine ["2. Shift & Overtime Logic"]
    C --> D{"Overtime / Late Punch?"}
    D -- Yes --> E["Supervisor Mobile Approval Queue"]
    D -- No --> F["Verified Timesheet Ledger"]
    E --> F
  end
  subgraph Payroll ["3. Payroll Processing"]
    F --> G["Automated Gross-to-Net Calculator"]
    G --> H["Statutory Deductions (PF / ESI / TDS)"]
    H --> I["Pre-Disbursement Audit Review"]
  end
  subgraph Disbursement ["4. Banking & Compliance"]
    I --> J["Direct Bank ACH Salary Export"]
    J --> K["Automated Payslip Distribution (SMS/Email)"]
    K --> L["Statutory Challan Generation"]
  end
  style A fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style F fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style J fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "nodes": [
                    {"id": "A", "label": "Biometric Kiosk Punch", "operation": "Worker biometric fingerprint or facial recognition punch", "inputs": ["Biometric Template"], "outputs": ["Timestamped Attendance Event"]},
                    {"id": "B", "label": "Offline Punch Buffer", "operation": "Local SQLite caching during network failure", "inputs": ["Punches"], "outputs": ["Buffered Queue"]},
                    {"id": "C", "label": "Shift Auto-Allocation", "operation": "Matches punch time to scheduled shift roster", "inputs": ["Shift Roster DB"], "outputs": ["Allocated Shift"]},
                    {"id": "E", "label": "Supervisor Mobile Approval", "operation": "Manager approves overtime or regularizes late punch", "inputs": ["Supervisor App"], "outputs": ["Approved Timesheet Line"]},
                    {"id": "G", "label": "Gross-to-Net Engine", "operation": "Applies wage rates, allowances, and incentives", "inputs": ["Salary Structure"], "outputs": ["Gross Pay"]},
                    {"id": "J", "label": "Direct Bank ACH Export", "operation": "Generates encrypted bank disbursement file", "inputs": ["Final Net Pay"], "outputs": ["Direct Bank Credit"]}
                ],
                "key_takeaways": [
                    "Eliminates manual paper muster rolls and supervisor buddy-punching",
                    "Evaluates complex rotational shift policies and statutory overtime rules automatically",
                    "Reduces monthly payroll closing cycle from 3 days to under 2 hours"
                ]
            },
            "architecture": {
                "type": "architecture",
                "title": "Workforce Time Capture & ERP Payroll Architecture",
                "subtitle": "Biometric Edge Terminals, Rule Engine, and Payroll Sync Bridge",
                "description": f"Production architecture for {company_name} capturing multi-shift attendance on shop-floor kiosks, evaluating complex overtime rules, and feeding verified records to payroll.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph EdgeCapture ["1. Shop-Floor Capture Layer"]
    B1["Biometric Fingerprint Terminals"]
    B2["Facial Recognition Kiosks"]
    B3["Supervisor Mobile Override App"]
  end
  subgraph Ingestion ["2. Real-Time Sync Daemon"]
    S1["Attendance Collector Microservice"]
    S2["Offline Punch Buffer DB"]
    B1 --> S1
    B2 --> S1
    B3 --> S1
    S1 <--> S2
  end
  subgraph Engine ["3. Shift & Overtime Rules Engine"]
    R1["Multi-Shift Allocation Logic"]
    R2["Overtime & Late Penalty Calculator"]
    R3["Supervisor Approval Workflow"]
    S1 --> R1
    R1 --> R2
    R2 --> R3
  end
  subgraph CorePayroll ["4. Payroll & Compliance Engine"]
    P1["Gross-to-Net Calculation Core"]
    P2["Statutory Deductions (PF/ESI/TDS)"]
    P3["Direct Bank Disbursement Bridge"]
    R3 --> P1
    P1 --> P2
    P2 --> P3
  end
  subgraph EnterpriseERP ["5. Enterprise Systems & Banking"]
    E1["SAP / Tally ERP Payroll Ledger"]
    E2["Corporate Banking ACH Gateway"]
    E3["Worker Mobile Payslip Portal"]
    P3 --> E1
    P3 --> E2
    P3 --> E3
  end
  style B2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style R1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style P1 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "layers": [
                    {"name": "1. Shop-Floor Capture", "badge": "Hardware Terminals", "items": ["Biometric Fingerprint Terminals", "Facial Recognition Kiosks", "Supervisor Mobile Override App"]},
                    {"name": "2. Ingestion & Buffer", "badge": "Sync Daemon", "items": ["Attendance Collector Microservice", "Offline Punch Buffer DB (SQLite)", "Heartbeat Monitor"]},
                    {"name": "3. Shift & Rules Engine", "badge": "Logic Core", "items": ["Multi-Shift Allocation Logic", "Overtime & Late Penalty Calculator", "Supervisor Approval Workflow"]},
                    {"name": "4. Payroll & Compliance", "badge": "Disbursement", "items": ["Gross-to-Net Calculation Core", "Statutory Deductions (PF/ESI/TDS)", "Direct Bank ACH Gateway"]},
                    {"name": "5. Enterprise & Banking", "badge": "External Systems", "items": ["SAP / Tally ERP Financial Ledger", "Corporate Banking ACH Gateway", "Worker Mobile Payslip Portal"]}
                ],
                "key_takeaways": [
                    "Sub-second sync latency from edge kiosks to central ledger",
                    "100% offline survivability preserves punches during network drops",
                    "Zero manual calculation errors in shift overtime and statutory compliance"
                ]
            },
            "modules": {
                "type": "modules",
                "title": "Enterprise Workforce Management Module Hierarchy",
                "subtitle": "Modular Pillars for Shop-Floor Attendance & Payroll Automation",
                "description": "Functional capability structure covering time capture, shift policies, statutory compliance, and banking integration.",
                "format": "tree",
                "pillars": [
                    {
                        "id": "capture",
                        "name": "Time & Attendance Capture",
                        "badge": "Edge Layer",
                        "description": "Biometric device synchronization, offline punch buffering, and kiosk health monitoring.",
                        "submodules": [
                            {"name": "Biometric & Kiosk Device Manager", "details": "Connects fingerprint, RFID, and facial recognition terminals over LAN/Wi-Fi."},
                            {"name": "Offline Resiliency Buffer", "details": "Caches up to 50,000 punches locally on edge gateways during network drops."},
                            {"name": "Geofenced Mobile Punching", "details": "GPS-validated mobile attendance for field drivers and off-site staff."}
                        ]
                    },
                    {
                        "id": "rules",
                        "name": "Shift & Roster Engine",
                        "badge": "Rules Logic",
                        "description": "Automated multi-shift allocation, grace periods, and overtime calculations.",
                        "submodules": [
                            {"name": "Dynamic Shift Roster", "details": "Multi-shift rotational schedules (Morning, Evening, Night) with auto-shift assignment."},
                            {"name": "Overtime & Late Rule Builder", "details": "Configurable overtime slabs, weekend premiums, and late grace period thresholds."},
                            {"name": "Approval Routing Workflow", "details": "Mobile and web authorization for shift swaps, overtime, and leave requests."}
                        ]
                    },
                    {
                        "id": "payroll",
                        "name": "Payroll & Statutory Engine",
                        "badge": "Core Engine",
                        "description": "Wage calculation, statutory compliance, and salary slip generation.",
                        "submodules": [
                            {"name": "Gross-to-Net Wage Calculator", "details": "Computes basic, DA, HRA, incentives, and attendance-linked earnings."},
                            {"name": "Statutory Deductions & Compliance", "details": "Automated calculation of Provident Fund (PF), ESI, Professional Tax, and TDS."},
                            {"name": "Digital Payslip & Worker Portal", "details": "Instant WhatsApp, SMS, and web portal delivery of encrypted payslip PDFs."}
                        ]
                    },
                    {
                        "id": "banking",
                        "name": "Banking & Financial Ledger",
                        "badge": "Integration",
                        "description": "Direct corporate bank disbursement and general ledger sync.",
                        "submodules": [
                            {"name": "Corporate Bank ACH Integration", "details": "Generates bank-format NEFT/RTGS/ACH disbursement files for 1-click salary release."},
                            {"name": "ERP Financial Bridge", "details": "Posts wage expense and statutory liability journals directly into SAP or Tally."},
                            {"name": "Audit & Compliance Reports", "details": "Form 16 generation, annual bonus registers, and labour inspector compliance sheets."}
                        ]
                    }
                ],
                "key_takeaways": [
                    "Modular structure supports deploying attendance capture first, followed by automated payroll",
                    "Automated statutory tables keep enterprise 100% compliant with labor regulations",
                    "Eliminates duplicate data entry between HR and finance departments"
                ]
            },
            "features": {
                "type": "features",
                "title": "Workforce & Payroll Capability Breakdown",
                "subtitle": "Functional Purpose, Relevant Module, Inputs, Outputs, and Dependencies",
                "description": f"Production capabilities designed for shop-floor workforce operations at {company_name}.",
                "format": "cards",
                "feature_groups": [
                    {
                        "category": "Time Capture & Ingestion",
                        "features": [
                            {
                                "name": "Biometric Edge Ingestion",
                                "purpose": "Captures worker punches from shop-floor biometric kiosks with sub-second acknowledgment.",
                                "module": "Time & Attendance Capture",
                                "inputs": ["Biometric Fingerprint/Face Scan", "Kiosk ID"],
                                "outputs": ["Validated Attendance Punch", "Kiosk Sound/LED Confirmation"],
                                "dependencies": ["Local Network Gateway"]
                            },
                            {
                                "name": "Offline Store-and-Forward Buffer",
                                "purpose": "Prevents punch loss during network outages by buffering up to 50,000 punches locally.",
                                "module": "Time & Attendance Capture",
                                "inputs": ["Offline Punches"],
                                "outputs": ["Automatic Batch Sync when Reconnected"],
                                "dependencies": ["Edge Gateway Storage"]
                            }
                        ]
                    },
                    {
                        "category": "Rules & Approvals",
                        "features": [
                            {
                                "name": "Multi-Shift Auto Allocation",
                                "purpose": "Automatically maps punch times to rotational shifts without manual supervisor assignment.",
                                "module": "Shift & Roster Engine",
                                "inputs": ["Punch Timestamp", "Shift Roster Table"],
                                "outputs": ["Allocated Shift ID", "Early/Late Flags"],
                                "dependencies": ["Roster Master"]
                            },
                            {
                                "name": "Supervisor Mobile Approval",
                                "purpose": "Enables shift supervisors to review and approve overtime directly on mobile devices.",
                                "module": "Shift & Roster Engine",
                                "inputs": ["Overtime Exceedance Alerts"],
                                "outputs": ["Supervisor Approval Signature", "Timesheet Release"],
                                "dependencies": ["Supervisor Mobile App"]
                            }
                        ]
                    },
                    {
                        "category": "Payroll & Banking",
                        "features": [
                            {
                                "name": "Automated Statutory Calculator",
                                "purpose": "Applies accurate PF, ESI, and tax deduction slabs to prevent statutory penalties.",
                                "module": "Payroll & Statutory Engine",
                                "inputs": ["Gross Wage Lines", "Statutory Slabs"],
                                "outputs": ["PF Challan File", "ESI Return XML", "Net Pay Ledger"],
                                "dependencies": ["Employee Master"]
                            },
                            {
                                "name": "Corporate Bank ACH Generator",
                                "purpose": "Exports 1-click encrypted bank salary payment files directly to corporate banking portal.",
                                "module": "Banking & Financial Ledger",
                                "inputs": ["Net Pay Ledger", "Bank Account Details"],
                                "outputs": ["Bank ACH / NEFT Batch File"],
                                "dependencies": ["ERP Finance Connector"]
                            }
                        ]
                    }
                ],
                "key_takeaways": [
                    "Direct bank payment file generation cuts payout turnaround by 80%",
                    "Eliminates timesheet tampering and unauthorized overtime payouts",
                    "Enforces statutory compliance with zero manual computation overhead"
                ]
            },
            "use_cases": {
                "type": "use_cases",
                "title": "Workforce Operational Scenarios & Journeys",
                "subtitle": "Actor Experiences, Root Friction, and Verified Process Solutions",
                "description": f"Real-world operational scenarios for shop-floor personnel and administrative teams at {company_name}.",
                "format": "scenarios",
                "scenarios": [
                    {
                        "actor": "Shop-Floor Shift Worker",
                        "role_badge": "Plant Labor",
                        "existing_problem": "Stands in long lines at shift changeover to punch manual paper card, leading to punch disputes and delayed line startups.",
                        "proposed_process": "Worker clocks in under 1 second at facial recognition terminal; visual display confirms shift allocation and punch acceptance instantly.",
                        "system_interaction": "Facial Terminal → Edge Gateway → Attendance Collector → Worker Confirmation Display",
                        "expected_outcome": "Shift changeover wait time reduced from 20 minutes to under 3 minutes; zero punch disputes."
                    },
                    {
                        "actor": "Shift Operations Supervisor",
                        "role_badge": "Line Management",
                        "existing_problem": "Spends 2 hours every morning cross-checking muster rolls and manually writing overtime slips on paper.",
                        "proposed_process": "Supervisor receives push notifications on mobile app for overtime and late punches, approving or adjusting with 1 tap.",
                        "system_interaction": "Supervisor Mobile App → WebSocket Alert Service → Rules Engine → Timesheet Ledger",
                        "expected_outcome": "Supervisor administrative workload reduced by 85%; eliminates unapproved overtime costs."
                    },
                    {
                        "actor": "Corporate HR & Payroll Manager",
                        "role_badge": "Finance & HR",
                        "existing_problem": "Takes 3 to 4 days at month-end to manually calculate wages, PF, ESI, and prepare bank salary files in Excel.",
                        "proposed_process": "System automatically computes gross-to-net wages from verified timesheets and outputs 1-click bank ACH and PF challan files.",
                        "system_interaction": "Web Payroll Console → Gross-to-Net Engine → Corporate Bank File Generator → ERP Ledger",
                        "expected_outcome": "Month-end payroll processing cycle reduced from 3 days to under 2 hours with 100% statutory accuracy."
                    }
                ],
                "key_takeaways": [
                    "Intuitive user interface requires zero worker training",
                    "Supervisors can manage approvals directly on the shop floor without returning to office desks",
                    "Complete audit trail provides full defense against labor compliance disputes"
                ]
            },
            "roadmap": {
                "type": "roadmap",
                "title": "Workforce Automation Rollout Roadmap",
                "subtitle": "4-Stage Implementation Plan (8 Weeks to Full Cutover)",
                "description": f"Phased implementation timeline designed for {company_name} ensuring smooth workforce transition without payroll disruptions.",
                "format": "roadmap",
                "mermaid_code": """flowchart LR
  P1["Phase 1: Shift Policy Audit<br/><b>Weeks 1-2</b><br/>Policy rules, roster & hardware specs"] --> P2["Phase 2: Terminal Staging<br/><b>Weeks 3-4</b><br/>Kiosk setup & edge sync testing"]
  P2 --> P3["Phase 3: Shadow Parallel Run<br/><b>Weeks 5-6</b><br/>Dual payroll run & variance check"]
  P3 --> P4["Phase 4: Full Go-Live<br/><b>Weeks 7-8</b><br/>Paperless payroll cutover & signoff"]
  style P1 fill:#F0F4F2,stroke:#68716D,stroke-width:2px,color:#191D1B
  style P2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P4 fill:#126D65,stroke:#104E49,stroke-width:2px,color:#ffffff""",
                "phases": [
                    {
                        "phase_number": 1,
                        "name": "Shift Policy & Hardware Audit",
                        "duration": "Weeks 1 - 2",
                        "status": "upcoming",
                        "description": "Cataloging rotational shift policies, overtime rules, statutory deduction slabs, and kiosk locations.",
                        "activities": [
                            "Audit shift timing, grace periods, and late deduction rules",
                            "Review PF, ESI, and tax deduction configuration requirements",
                            "Survey shop-floor entry gates for terminal mounting and LAN wiring"
                        ],
                        "deliverables": [
                            "Shift Policy Specification Document",
                            "Kiosk Placement & Network Map",
                            "Hardware Procurement Bill of Materials"
                        ],
                        "dependencies": ["HR policy document & plant electrical access"]
                    },
                    {
                        "phase_number": 2,
                        "name": "Kiosk Staging & Edge Sync Setup",
                        "duration": "Weeks 3 - 4",
                        "status": "upcoming",
                        "description": "Deploying biometric kiosks, configuring local SQLite buffers, and enrolling worker templates.",
                        "activities": [
                            "Mount biometric fingerprint and facial kiosks at plant gates",
                            "Enroll worker biometric credentials and map to Employee IDs",
                            "Verify edge offline store-and-forward sync under simulated network drops"
                        ],
                        "deliverables": [
                            "Active Shop-Floor Kiosk Network",
                            "Enrolled Employee Biometric Database",
                            "Edge Sync Reliability Validation Signoff"
                        ],
                        "dependencies": ["Phase 1 Hardware Procurement"]
                    },
                    {
                        "phase_number": 3,
                        "name": "Shadow Parallel Payroll Run",
                        "duration": "Weeks 5 - 6",
                        "status": "upcoming",
                        "description": "Running automated system in parallel with legacy manual payroll for one monthly cycle.",
                        "activities": [
                            "Capture live attendance across all 3 shifts",
                            "Calculate shadow payroll and compare against legacy manual muster roll",
                            "Train shift supervisors on mobile overtime approval app"
                        ],
                        "deliverables": [
                            "Dual-Run Variance Reconciliation Report",
                            "Supervisor Training Completion Signoff",
                            "Tuned Overtime & Grace Period Rules"
                        ],
                        "dependencies": ["Phase 2 Active Kiosk Network"]
                    },
                    {
                        "phase_number": 4,
                        "name": "Full Production Cutover & Support",
                        "duration": "Weeks 7 - 8",
                        "status": "upcoming",
                        "description": "Decommissioning paper registers, activating corporate bank ACH export, and ongoing hypercare.",
                        "activities": [
                            "Complete production cutover to automated timesheets",
                            "Execute 1st live automated bank salary disbursement",
                            "Deliver digital payslips via SMS and web portal"
                        ],
                        "deliverables": [
                            "Production Go-Live Certificate",
                            "1st Automated Bank Salary Payout Confirmation",
                            "Ongoing SLA Support Agreement"
                        ],
                        "dependencies": ["Phase 3 Dual-Run Variance Approval"]
                    }
                ],
                "key_takeaways": [
                    "Shadow parallel run in Phase 3 guarantees zero risk of salary miscalculation",
                    "Supervisor mobile app prevents month-end overtime approval bottlenecks",
                    "Complete digital audit trail protects enterprise against statutory penalties"
                ]
            }
        }

        metrics = [
            {"label": "Punch-to-Ledger Latency", "value": "< 1.5s", "change": "Real-time", "source": "Biometric Edge Sync Benchmark"},
            {"label": "Payroll Processing Cycle", "value": "2 hours", "change": "-80%", "source": "Field Implementation Data"},
            {"label": "Timesheet Discrepancies", "value": "Near Zero", "change": "-99%", "source": "Automated Policy Validation"},
            {"label": "Supervisor Admin Hours", "value": "15 mins/day", "change": "-85%", "source": "Time-Motion Study"}
        ]

        follow_up_questions = [
            "📐 Visualize Workflow",
            "🏛️ System Architecture",
            "🌳 Explore Modules Hierarchy",
            "📦 View Features Breakdown",
            "👥 Inspect Use Cases",
            "🗺️ Implementation Roadmap"
        ]

        ai_introduction = (
            f"Based on your workforce management requirements for **{company_name}**, here is an interactive enterprise solution presentation "
            f"covering automated biometric attendance capture, shift rules evaluation, statutory compliance, gross-to-net payroll processing, "
            f"and rollout roadmap."
        )

    # 3. ASSET MAINTENANCE & MACHINE HEALTH (CALTRACK)
    elif domain_key == 'maintenance':
        tabs_data = {
            "workflow": {
                "type": "workflow",
                "title": "Machine Telemetry & Predictive Maintenance Workflow",
                "subtitle": "From Sensor Anomaly Detection to Work Order Closure",
                "description": f"Closed-loop asset maintenance workflow for {company_name} preventing unplanned shop-floor downtime.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph Monitoring ["1. Continuous Health Monitoring"]
    M1["IoT Vibration & Temperature Sensors"] --> M2["Modbus / MQTT Edge Gateway"]
    M2 --> M3["Time-Series Baseline Comparison"]
    M3 --> M4{"Anomaly Detected?"}
  end
  subgraph Triage ["2. Triage & Dispatch"]
    M4 -- Yes --> T1["Automated Criticality Assessment"]
    M4 -- No --> M1
    T1 --> T2["Generate CMMS Work Order"]
    T2 --> T3["Assign Qualified Shift Technician"]
  end
  subgraph Execution ["3. Repair & Spares"]
    T3 --> E1["Technician Inspects Machine with Mobile App"]
    E1 --> E2["Issue Spares from Tool Room / Crib"]
    E2 --> E3["Execute Preventive PM / Bearing Swap"]
  end
  subgraph Verification ["4. Restart & Validation"]
    E3 --> V1["Post-Repair Sensor Baseline Check"]
    V1 --> V2["Supervisor Work-Order Signoff"]
    V2 --> V3["Record MTTR & Uptime in ERP"]
  end
  style M1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style T2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style V2 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "nodes": [
                    {"id": "M1", "label": "Sensor Telemetry Ingestion", "operation": "High-frequency vibration and temperature sampling", "inputs": ["Piezoelectric Accelerometer", "PT100 RTD"], "outputs": ["Raw Telemetry Stream"]},
                    {"id": "M3", "label": "Baseline Comparison", "operation": "Compares FFT frequency spectrum against ISO 10816 vibration standards", "inputs": ["ISO Vibration Thresholds"], "outputs": ["Anomaly Score"]},
                    {"id": "T2", "label": "CMMS Work Order Creation", "operation": "Automatically generates digital work order with OEM manual link", "inputs": ["Asset ID", "Failure Signature"], "outputs": ["Work Order #"]},
                    {"id": "E2", "label": "Spares Reservation", "operation": "Automates stock check in tool crib / spare store", "inputs": ["Bill of Materials"], "outputs": ["Reserved Replacement Bearing"]},
                    {"id": "V1", "label": "Post-Repair Baseline Check", "operation": "Validates vibration amplitude returned to normal green zone", "inputs": ["Live Sensor Feed"], "outputs": ["Clearance Certificate"]}
                ],
                "key_takeaways": [
                    "Provides 12 to 48 hours early warning before mechanical bearing catastrophic failure",
                    "Automatically dispatches qualified technician with step-by-step OEM repair checklist",
                    "Reduces Mean Time to Repair (MTTR) by 45% through pre-reserved replacement spares"
                ]
            },
            "architecture": {
                "type": "architecture",
                "title": "Industrial IoT & Predictive Maintenance Architecture",
                "subtitle": "Shop-Floor Sensors, Edge Gateway, Analytics Engine, and Mobile CMMS",
                "description": f"Production architecture for {company_name} connecting industrial machinery to cloud diagnostics and technician mobility.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph ShopFloor ["1. Shop-Floor Machinery & Sensors"]
    S1["Vibration Accelerometers (ISO 10816)"]
    S2["Thermal Temperature Probes (PT100)"]
    S3["Current Transformers & Power Meters"]
  end
  subgraph EdgeGateway ["2. Industrial Edge Ingestion"]
    G1["Modbus RS-485 / MQTT Gateway"]
    G2["Edge Anomaly Detection Daemon"]
    S1 --> G1
    S2 --> G1
    S3 --> G1
    G1 --> G2
  end
  subgraph CloudPlatform ["3. Diagnostics & CMMS Platform"]
    A1["Time-Series Telemetry Store"]
    A2["Predictive Failure Pattern Model"]
    A3["Automated Work-Order Dispatch Engine"]
    G2 --> A1
    A1 --> A2
    A2 --> A3
  end
  subgraph MobilityERP ["4. Technician Mobility & ERP"]
    T1["Technician Handheld Mobile App"]
    T2["Spares & Tool Crib Inventory Sync"]
    T3["SAP / Tally Plant Maintenance Ledger"]
    A3 --> T1
    A3 --> T2
    A3 --> T3
  end
  style G1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style A2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style T1 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "layers": [
                    {"name": "1. Machinery & Sensors", "badge": "Physical Assets", "items": ["Tri-axial Vibration Accelerometers", "Thermal Temperature Probes (PT100)", "Machine Current Transformers (CTs)"]},
                    {"name": "2. Edge Ingestion", "badge": "Industrial Gateways", "items": ["Modbus RS-485 / MQTT Edge Gateway", "Local Threshold Filter Daemon", "Offline Telemetry Buffer"]},
                    {"name": "3. Diagnostics & CMMS", "badge": "Analytics Core", "items": ["Time-Series Telemetry Store", "Predictive Failure Pattern Model (FFT)", "Automated Work-Order Dispatch Engine"]},
                    {"name": "4. Mobility & Enterprise", "badge": "Execution & ERP", "items": ["Technician Handheld Mobile App", "Tool Crib & Spares Inventory Bridge", "SAP PM / Tally Asset Ledger"]}
                ],
                "key_takeaways": [
                    "Detects mechanical bearing wear and heat anomalies before catastrophic stoppage",
                    "Rugged technician mobile app displays schematics and repair history on machine side",
                    "Live bidirectional sync updates machine MTBF and MTTR metrics in corporate ERP"
                ]
            },
            "modules": {
                "type": "modules",
                "title": "CALTRACK Predictive Maintenance Module Hierarchy",
                "subtitle": "Asset Intelligence, Telemetry Ingestion, CMMS, and Spares",
                "description": "Functional capabilities supporting asset health monitoring, predictive maintenance, and technician mobility.",
                "format": "tree",
                "pillars": [
                    {
                        "id": "telemetry",
                        "name": "Machine Telemetry & IoT",
                        "badge": "Edge Layer",
                        "description": "Real-time vibration, temperature, and power ingestion from rotating machinery.",
                        "submodules": [
                            {"name": "Sensor Ingestion Gateway", "details": "Ingests Modbus, MQTT, and analog 4-20mA sensor feeds at sub-second intervals."},
                            {"name": "FFT Spectrum Analyzer", "details": "Performs Fast Fourier Transform (FFT) analysis to identify bearing and gear mesh frequencies."},
                            {"name": "Threshold & Baseline Manager", "details": "Configurable vibration velocity baselines compliant with ISO 10816 standards."}
                        ]
                    },
                    {
                        "id": "diagnostics",
                        "name": "Predictive Failure Analytics",
                        "badge": "AI Diagnostics",
                        "description": "Pattern recognition algorithms predicting remaining useful life and failure risks.",
                        "submodules": [
                            {"name": "Anomaly Detection Engine", "details": "Identifies early-stage bearing wear, misalignment, unbalance, and looseness."},
                            {"name": "Remaining Useful Life (RUL) Predictor", "details": "Estimates operating hours remaining before component failure occurs."},
                            {"name": "Criticality Matrix & Scoring", "details": "Ranks machines by operational impact to prioritize urgent maintenance tasks."}
                        ]
                    },
                    {
                        "id": "cmms",
                        "name": "CMMS & Work-Order Dispatch",
                        "badge": "Execution",
                        "description": "Automated work-order generation, technician scheduling, and mobile execution.",
                        "submodules": [
                            {"name": "Automated Work-Order Generator", "details": "Instantly generates maintenance job cards upon confirmed anomaly triggers."},
                            {"name": "Technician Mobile App", "details": "Displays step-by-step repair checklists, SOP diagrams, and torque specifications."},
                            {"name": "Post-Repair Signoff & Verification", "details": "Requires sensor re-verification before closing the work order and clearing machine for restart."}
                        ]
                    },
                    {
                        "id": "spares",
                        "name": "Spares & Asset Lifecycle",
                        "badge": "Enterprise Foundation",
                        "description": "Tool crib coordination, spare part reservation, and ERP synchronization.",
                        "submodules": [
                            {"name": "Spare Parts & BOM Linkage", "details": "Links machine bill of materials to central warehouse inventory for auto-reservation."},
                            {"name": "MTBF & MTTR Analytics", "details": "Real-time telemetry tracking Mean Time Between Failures and Mean Time to Repair."},
                            {"name": "ERP Maintenance Sync", "details": "Bidirectional ledger bridge with SAP PM, Tally, or custom ERP systems."}
                        ]
                    }
                ],
                "key_takeaways": [
                    "Direct linkage between anomaly detection and spare parts reservation prevents repair delays",
                    "Post-repair sensor verification ensures machines are not restarted in an unsafe condition",
                    "Complies with ISO 10816 industrial vibration standards"
                ]
            },
            "features": {
                "type": "features",
                "title": "Predictive Maintenance Feature Breakdown",
                "subtitle": "Functional Purpose, Relevant Module, Inputs, Outputs, and Dependencies",
                "description": f"Targeted predictive capabilities designed for heavy manufacturing machinery at {company_name}.",
                "format": "cards",
                "feature_groups": [
                    {
                        "category": "Sensor Ingestion & Edge",
                        "features": [
                            {
                                "name": "Vibration & Thermal Telemetry",
                                "purpose": "Continuously measures machine vibration velocity (mm/s) and bearing surface temperature.",
                                "module": "Machine Telemetry & IoT",
                                "inputs": ["Piezoelectric Accelerometer", "PT100 Temperature Probe"],
                                "outputs": ["RMS Velocity", "Peak Acceleration", "Surface Temperature"],
                                "dependencies": ["Industrial Edge Gateway"]
                            },
                            {
                                "name": "FFT Spectrum Analysis",
                                "purpose": "Decomposes vibration signals into frequency spectra to pinpoint bearing race or cage defects.",
                                "module": "Predictive Failure Analytics",
                                "inputs": ["Raw Vibration Time-Domain Waveform"],
                                "outputs": ["Frequency Spectrum Peaks", "Harmonic Distortion Flags"],
                                "dependencies": ["Edge Gateway Analytics"]
                            }
                        ]
                    },
                    {
                        "category": "Work-Order & Mobility",
                        "features": [
                            {
                                "name": "Automated CMMS Dispatch",
                                "purpose": "Automatically creates and assigns work orders to the on-duty maintenance technician.",
                                "module": "CMMS & Work-Order Dispatch",
                                "inputs": ["Anomaly Exceedance Alert", "Technician Shift Roster"],
                                "outputs": ["Assigned Work Order Card", "Mobile Push Notification"],
                                "dependencies": ["Technician Mobile App"]
                            },
                            {
                                "name": "Mobile Step-by-Step SOP Checklist",
                                "purpose": "Guides technicians through standard operating procedures and safety lockout protocols.",
                                "module": "CMMS & Work-Order Dispatch",
                                "inputs": ["Work Order ID", "Machine Model"],
                                "outputs": ["Logged Inspection Checklist", "Tagged Photos of Replaced Parts"],
                                "dependencies": ["Asset Master"]
                            }
                        ]
                    },
                    {
                        "category": "Spares & Reliability",
                        "features": [
                            {
                                "name": "Automated Spares Reservation",
                                "purpose": "Checks and reserves critical replacement bearings and seals in the tool crib upon alert.",
                                "module": "Spares & Asset Lifecycle",
                                "inputs": ["Machine Asset BOM", "Work Order Type"],
                                "outputs": ["Tool Crib Pick Slip", "ERP Material Reservation"],
                                "dependencies": ["Warehouse WMS / Crib Sync"]
                            },
                            {
                                "name": "MTBF & MTTR Telemetry Dashboard",
                                "purpose": "Calculates real-time asset reliability metrics and availability percentages for executive review.",
                                "module": "Spares & Asset Lifecycle",
                                "inputs": ["Machine Run Hours", "Downtime Duration Logs"],
                                "outputs": ["Live MTBF / MTTR Dashboard", "SLA Performance Report"],
                                "dependencies": ["Operational DB"]
                            }
                        ]
                    }
                ],
                "key_takeaways": [
                    "Early warning prevents sudden catastrophic line stoppages and unbudgeted repair costs",
                    "Pre-reserved spares ensure technicians have replacement parts ready before machine teardown",
                    "Audit trail provides complete equipment maintenance history for warranty and safety audits"
                ]
            },
            "use_cases": {
                "type": "use_cases",
                "title": "Machine Maintenance Scenarios & Journeys",
                "subtitle": "Shop-Floor Personnel Roles, Existing Challenges, and Digital Outcomes",
                "description": f"Real-world maintenance scenarios designed for reliability and plant engineering teams at {company_name}.",
                "format": "scenarios",
                "scenarios": [
                    {
                        "actor": "Machine Operator",
                        "role_badge": "Production Floor",
                        "existing_problem": "Notices unusual motor vibration during a shift but has no objective tool to measure severity, letting the line run until failure occurs.",
                        "proposed_process": "Edge sensor detects vibration spike exceeding ISO thresholds, flashes an advisory amber light on the operator console, and auto-alerts maintenance.",
                        "system_interaction": "Vibration Sensor → Edge Gateway → Operator Tower Light → Maintenance Notification",
                        "expected_outcome": "Catastrophic machine seizure prevented; maintenance intervention scheduled during planned shift break."
                    },
                    {
                        "actor": "Shift Maintenance Technician",
                        "role_badge": "Field Engineering",
                        "existing_problem": "Dispatched without clear diagnostic information; spends 45 minutes diagnosing the root cause and searching for replacement bearings.",
                        "proposed_process": "Technician opens mobile app showing exact FFT diagnostic (inner race bearing wear), recommended replacement part number, and pre-reserved crib bin location.",
                        "system_interaction": "Technician Mobile Tablet → CMMS Dispatch API → Tool Crib Inventory Ledger",
                        "expected_outcome": "Mean Time to Repair (MTTR) reduced by 45%; repair executed correctly on the first attempt."
                    },
                    {
                        "actor": "Plant Maintenance Head",
                        "role_badge": "Plant Leadership",
                        "existing_problem": "Relies on manual paper logbooks; cannot identify chronic repeat failures across production lines.",
                        "proposed_process": "Live executive reliability dashboard displays MTBF trends, pending PM schedules, asset health scores, and spares consumption.",
                        "system_interaction": "Web CMMS Dashboard → Time-Series Analytics → ERP Maintenance Ledger",
                        "expected_outcome": "Unplanned plant downtime reduced by 38%; spare parts inventory carrying costs lowered by 20%."
                    }
                ],
                "key_takeaways": [
                    "Empowers operators with clear visual machine health indicators without requiring engineering expertise",
                    "Reduces technician diagnostic guesswork through automated frequency spectrum analysis",
                    "Provides plant leadership with verified MTBF and MTTR metrics to guide capital expenditure"
                ]
            },
            "roadmap": {
                "type": "roadmap",
                "title": "Predictive Maintenance Rollout Roadmap",
                "subtitle": "4-Stage Implementation Plan (10 Weeks to Full Production)",
                "description": f"Phased deployment roadmap for {company_name} ensuring machine connectivity without interrupting daily production lines.",
                "format": "roadmap",
                "mermaid_code": """flowchart LR
  P1["Phase 1: Critical Asset Audit<br/><b>Weeks 1-2</b><br/>Asset criticality & sensor mounting plan"] --> P2["Phase 2: Gateway & Sensor Mount<br/><b>Weeks 3-5</b><br/>Mounting, edge gateways & network"]
  P2 --> P3["Phase 3: Baseline & AI Training<br/><b>Weeks 6-8</b><br/>Baseline calibration & model tuning"]
  P3 --> P4["Phase 4: Full CMMS Dispatch<br/><b>Weeks 9-10</b><br/>Automated dispatch & team signoff"]
  style P1 fill:#F0F4F2,stroke:#68716D,stroke-width:2px,color:#191D1B
  style P2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P4 fill:#126D65,stroke:#104E49,stroke-width:2px,color:#ffffff""",
                "phases": [
                    {
                        "phase_number": 1,
                        "name": "Asset Criticality Audit & Sensor Specification",
                        "duration": "Weeks 1 - 2",
                        "status": "upcoming",
                        "description": "Ranking plant machinery by production criticality and specifying sensor mounting points.",
                        "activities": [
                            "Conduct Failure Mode and Effects Analysis (FMEA) on top production assets",
                            "Determine accelerometer and temperature probe mounting locations",
                            "Survey shop-floor Modbus RS-485 and Wi-Fi infrastructure"
                        ],
                        "deliverables": [
                            "Plant Asset Criticality Matrix",
                            "Sensor Procurement & Wiring Blueprint",
                            "Implementation Schedule"
                        ],
                        "dependencies": ["Machine maintenance history & electrical access"]
                    },
                    {
                        "phase_number": 2,
                        "name": "Hardware Mounting & Edge Ingestion Setup",
                        "duration": "Weeks 3 - 5",
                        "status": "upcoming",
                        "description": "Mounting piezoelectric sensors, wiring industrial edge gateways, and verifying data stream.",
                        "activities": [
                            "Mount vibration and temperature sensors on bearings and motors",
                            "Install and configure industrial edge gateways with offline buffering",
                            "Verify sub-second telemetry ingestion to time-series database"
                        ],
                        "deliverables": [
                            "Installed Sensor Infrastructure",
                            "Configured Edge Gateways",
                            "Live Telemetry Ingestion Verification Report"
                        ],
                        "dependencies": ["Phase 1 Sensor Specification signoff"]
                    },
                    {
                        "phase_number": 3,
                        "name": "Baseline Profiling & Model Calibration",
                        "duration": "Weeks 6 - 8",
                        "status": "upcoming",
                        "description": "Recording machine normal running baselines across load cycles and tuning anomaly thresholds.",
                        "activities": [
                            "Record baseline vibration spectra across no-load, partial-load, and full-load states",
                            "Calibrate ISO 10816 velocity warning and trip thresholds",
                            "Train technicians on mobile work order and diagnostic app"
                        ],
                        "deliverables": [
                            "Machine Baseline Vibration Profiles",
                            "Configured ISO Threshold Rules",
                            "Technician Competency Signoff"
                        ],
                        "dependencies": ["Phase 2 Active Telemetry Ingestion"]
                    },
                    {
                        "phase_number": 4,
                        "name": "Automated CMMS Dispatch Go-Live",
                        "duration": "Weeks 9 - 10",
                        "status": "upcoming",
                        "description": "Activating automated work-order generation, tool crib spares reservation, and executive dashboards.",
                        "activities": [
                            "Activate automated work-order generation on verified anomaly triggers",
                            "Connect tool crib inventory for automated spares reservation",
                            "Launch executive MTBF/MTTR dashboards for maintenance leadership"
                        ],
                        "deliverables": [
                            "Production Go-Live Certificate",
                            "Live Executive Reliability Dashboard",
                            "24/7 SLA Support Agreement"
                        ],
                        "dependencies": ["Phase 3 Baseline Verification Approval"]
                    }
                ],
                "key_takeaways": [
                    "Non-intrusive sensor mounting executed during routine shift changeover without production downtime",
                    "ISO 10816 baseline calibration eliminates false alarm nuisance notifications",
                    "Technicians receive hands-on training using live simulated anomaly scenarios"
                ]
            }
        }

        metrics = [
            {"label": "Unplanned Downtime Reduction", "value": "-38%", "change": "Fewer Breakdowns", "source": "CALTRACK Deployment Benchmark"},
            {"label": "Mean Time to Repair (MTTR)", "value": "-45%", "change": "Faster Dispatch", "source": "Field Implementation Data"},
            {"label": "Telemetry Sampling Interval", "value": "1.0 sec", "change": "Real-time", "source": "Edge Gateway Stream"},
            {"label": "Spares Availability Rate", "value": "99%", "change": "Store Sync", "source": "Tool Crib Integration"}
        ]

        follow_up_questions = [
            "📐 Visualize Workflow",
            "🏛️ System Architecture",
            "🌳 Explore Modules Hierarchy",
            "📦 View Features Breakdown",
            "👥 Inspect Use Cases",
            "🗺️ Implementation Roadmap"
        ]

        ai_introduction = (
            f"Based on your asset maintenance and machine reliability requirements for **{company_name}**, here is an interactive enterprise solution presentation "
            f"covering IoT sensor telemetry, predictive failure analysis, automated CMMS work-order dispatch, technician mobility, and rollout roadmap."
        )

    # 4. ENERGY MANAGEMENT & SUSTAINABILITY (CALems)
    elif domain_key == 'energy':
        tabs_data = {
            "workflow": {
                "type": "workflow",
                "title": "Plant Energy Monitoring & Peak Shaving Workflow",
                "subtitle": "From Machine Power Sub-Metering to Automated Peak Penalty Prevention",
                "description": f"Closed-loop energy optimization workflow for {company_name} eliminating maximum demand penalty charges.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph Metering ["1. Sub-Metering & Power Ingestion"]
    E1["Multifunction Energy Meters (RS-485)"] --> E2["Edge Collector Gateway"]
    E2 --> E3["Time-Series Power Telemetry DB"]
  end
  subgraph Analysis ["2. Real-Time Demand Forecasting"]
    E3 --> A1["Live kVA / kW Demand Tracker"]
    A1 --> A2{"Approaching Peak Contract Limit?"}
    A2 -- Yes --> A3["Automated Peak Penalty Alert"]
    A2 -- No --> E1
  end
  subgraph Optimization ["3. Load Shaving & Factor Control"]
    A3 --> O1["Stagger Non-Critical Auxiliary Loads"]
    O1 --> O2["Automatic Capacitor Bank APFC Sync"]
    O2 --> O3["Restore Power Factor to > 0.99"]
  end
  subgraph Reporting ["4. Accounting & ESG Compliance"]
    O3 --> R1["Specific Energy Consumption (SEC) / Ton"]
    R1 --> R2["Shift-Wise Cost Center Allocation"]
    R2 --> R3["Automated ESG Carbon Disclosure Report"]
  end
  style E1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style A3 fill:#FDF3F2,stroke:#F1B5B2,stroke-width:2px,color:#B91C1C
  style O3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style R3 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "nodes": [
                    {"id": "E1", "label": "Multifunction Energy Meters", "operation": "High-accuracy Class 0.5s sub-metering on feeders and machines", "inputs": ["CT / PT Signals"], "outputs": ["RS-485 Modbus Telemetry"]},
                    {"id": "A1", "label": "Demand Forecasting Engine", "operation": "15-minute sliding window demand calculation", "inputs": ["Power Telemetry"], "outputs": ["Projected kVA Demand"]},
                    {"id": "A3", "label": "Peak Penalty Alert", "condition": "Demand > 85% of Contracted MD", "operation": "Triggers immediate SMS/WhatsApp notification to plant engineers", "inputs": ["Contract Demand Limit"], "outputs": ["Load Shaving Instruction"]},
                    {"id": "O2", "label": "APFC Capacitor Sync", "operation": "Maintains lagging power factor close to unity (0.995)", "inputs": ["Reactive Power (kVAR)"], "outputs": ["Capacitor Step Switching"]},
                    {"id": "R1", "label": "Specific Energy Consumption (SEC)", "operation": "Normalizes energy consumption against finished production output", "inputs": ["MES Production Tonnage", "Total kWh"], "outputs": ["kWh / Metric Ton"]}
                ],
                "key_takeaways": [
                    "Proactive 15-minute sliding window forecasting prevents costly utility maximum demand penalties",
                    "Granular sub-metering allocates electricity costs to specific machines rather than generic overheads",
                    "Automated ESG reporting complies with corporate carbon footprint disclosure standards"
                ]
            },
            "architecture": {
                "type": "architecture",
                "title": "CALems Industrial Energy Management Architecture",
                "subtitle": "Multifunction Sub-Meters, Modbus Gateways, Analytics Core, and ESG Reporting",
                "description": f"Production architecture for {company_name} monitoring plant-wide electrical infrastructure from main incomers to machine terminals.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph PlantMeters ["1. Sub-Metering Hardware Layer"]
    M1["Incomer Class 0.5s Grid Energy Meters"]
    M2["Shop-Floor Machine Sub-Meters (RS-485)"]
    M3["Diesel Generator (DG) Fuel & Energy Meters"]
  end
  subgraph EdgeIngestion ["2. Industrial Edge Ingestion"]
    G1["RS-485 to Ethernet Modbus Gateways"]
    G2["Edge Telemetry Buffer & Heartbeat"]
    M1 --> G1
    M2 --> G1
    M3 --> G1
    G1 --> G2
  end
  subgraph AnalyticsCore ["3. CALems Analytics Core"]
    C1["Time-Series Energy Telemetry DB"]
    C2["15-Min Sliding Window Demand Forecaster"]
    C3["Harmonics & Power Factor Analyzer"]
    G2 --> C1
    C1 --> C2
    C1 --> C3
  end
  subgraph Dashboards ["4. Portals & Enterprise Systems"]
    D1["Executive Energy Command Center"]
    D2["Automated Peak Penalty Alert Daemon"]
    D3["ERP Cost-Center Accounting Bridge"]
    C2 --> D1
    C2 --> D2
    C3 --> D3
  end
  style G1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style C2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style D1 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "layers": [
                    {"name": "1. Sub-Metering Hardware", "badge": "Electrical Assets", "items": ["Class 0.5s Main Incomer Energy Meters", "Feeder & Machine Modbus Sub-Meters", "DG Set Electronic Fuel & Energy Sensors"]},
                    {"name": "2. Edge Ingestion", "badge": "Industrial Bus", "items": ["RS-485 to Ethernet Modbus Gateways", "Edge Telemetry Buffer (SQLite)", "Network Heartbeat Monitor"]},
                    {"name": "3. Analytics Core", "badge": "Engine", "items": ["Time-Series Power Telemetry DB", "15-Minute Sliding Window Demand Forecaster", "Total Harmonic Distortion (THD) Analyzer"]},
                    {"name": "4. Portals & ERP", "badge": "Dashboards & Accounting", "items": ["Executive Energy Command Center", "WhatsApp / SMS Peak Penalty Alert Daemon", "SAP / Tally Cost-Center Expense Bridge"]}
                ],
                "key_takeaways": [
                    "RS-485 daisy-chain wiring minimizes factory cabling and installation costs",
                    "Sub-metering detects idle machine power wastage during shift changeovers",
                    "Seamless export to corporate ERP allocates exact power costs to finished product batches"
                ]
            },
            "modules": {
                "type": "modules",
                "title": "CALems Enterprise Energy Module Hierarchy",
                "subtitle": "Modular Architecture for Power Sub-Metering & ESG Compliance",
                "description": "Functional capability structure verified against official CALems specifications.",
                "format": "tree",
                "pillars": [
                    {
                        "id": "metering",
                        "name": "Sub-Metering & Power Quality",
                        "badge": "Core Metering",
                        "description": "High-precision electrical measurement and power quality telemetry.",
                        "submodules": [
                            {"name": "Class 0.5s Incomer Metering", "details": "Real-time monitoring of voltage, current, active/reactive power, and frequency."},
                            {"name": "Harmonic Distortion Analyzer", "details": "Monitors Total Harmonic Distortion (THD) up to 31st harmonic to protect sensitive electronics."},
                            {"name": "Power Factor & APFC Telemetry", "details": "Tracks lagging power factor to avoid utility penalties and optimize capacitor banks."}
                        ]
                    },
                    {
                        "id": "demand",
                        "name": "Peak Demand Mitigation",
                        "badge": "Cost Optimization",
                        "description": "Demand forecasting algorithms preventing contractual maximum demand penalties.",
                        "submodules": [
                            {"name": "15-Minute Sliding Window Forecaster", "details": "Mirrors utility billing algorithms to project demand peaks 10 minutes in advance."},
                            {"name": "Automated Shaving Alert Engine", "details": "Sends instant push alerts to plant engineers when demand exceeds 85% of contract limit."},
                            {"name": "Auxiliary Load Interlocking", "details": "Provides signals to stagger air compressors, chillers, and induction furnaces."}
                        ]
                    },
                    {
                        "id": "sec",
                        "name": "Specific Energy Consumption (SEC)",
                        "badge": "Productivity",
                        "description": "Energy benchmarking normalized against production tonnage and machine cycles.",
                        "submodules": [
                            {"name": "Machine-Level Cost Allocation", "details": "Allocates exact electricity expenditure to production lines rather than overheads."},
                            {"name": "Idle Power Waste Identifier", "details": "Detects machines left powered on during lunch breaks and shift changeovers."},
                            {"name": "Shift-Wise Energy Benchmarks", "details": "Compares energy efficiency across operating shifts to identify best practices."}
                        ]
                    },
                    {
                        "id": "esg",
                        "name": "ESG & Carbon Compliance",
                        "badge": "Sustainability",
                        "description": "Automated greenhouse gas accounting and carbon footprint reporting.",
                        "submodules": [
                            {"name": "Scope 1 & Scope 2 Emissions Tracker", "details": "Converts electricity and diesel fuel consumption into verified CO2-equivalent metrics."},
                            {"name": "Renewable Energy Integration", "details": "Tracks rooftop solar generation, captive consumption, and net metering credits."},
                            {"name": "ISO 50001 Energy Audit Export", "details": "Generates 1-click compliance audit reports for statutory environmental authorities."}
                        ]
                    }
                ],
                "key_takeaways": [
                    "Granular sub-metering eliminates utility billing discrepancies",
                    "Peak demand mitigation pays for the system within 6 to 9 months",
                    "Automated carbon reporting prepares enterprise for global supply chain ESG requirements"
                ]
            },
            "features": {
                "type": "features",
                "title": "CALems Energy Management Capability Breakdown",
                "subtitle": "Functional Purpose, Relevant Module, Inputs, Outputs, and Dependencies",
                "description": f"Targeted energy optimization capabilities designed for industrial facilities at {company_name}.",
                "format": "cards",
                "feature_groups": [
                    {
                        "category": "Sub-Metering & Power Quality",
                        "features": [
                            {
                                "name": "Class 0.5s Sub-Metering Ingestion",
                                "purpose": "Captures voltage, current, kW, kVA, and power factor from shop-floor electrical feeders.",
                                "module": "Sub-Metering & Power Quality",
                                "inputs": ["CT/PT Secondary Current", "Modbus RS-485 Bus"],
                                "outputs": ["Real-Time Energy Telemetry Stream"],
                                "dependencies": ["Multifunction Energy Meters"]
                            },
                            {
                                "name": "Total Harmonic Distortion (THD) Monitoring",
                                "purpose": "Detects excessive harmonic currents caused by VFDs to prevent transformer overheating.",
                                "module": "Sub-Metering & Power Quality",
                                "inputs": ["Harmonic Voltage/Current Signals"],
                                "outputs": ["THD Percentage Alert", "Filter Replacement Recommendation"],
                                "dependencies": ["Power Quality Meters"]
                            }
                        ]
                    },
                    {
                        "category": "Demand Forecasting & Peak Shaving",
                        "features": [
                            {
                                "name": "15-Minute Sliding Window Forecaster",
                                "purpose": "Forecasts contract demand exceedances 10 minutes before the utility meter triggers a penalty.",
                                "module": "Peak Demand Mitigation",
                                "inputs": ["Live Power Ingestion", "Utility Contract MD Limit"],
                                "outputs": ["Projected 15-Min Average kVA", "Penalty Risk Level"],
                                "dependencies": ["Edge Gateway Stream"]
                            },
                            {
                                "name": "Automated WhatsApp / SMS Alert Daemon",
                                "purpose": "Broadcasts high-priority alerts to plant engineers to stagger non-essential loads.",
                                "module": "Peak Demand Mitigation",
                                "inputs": ["Penalty Risk Level > Threshold"],
                                "outputs": ["Instant WhatsApp & SMS Notifications"],
                                "dependencies": ["Notification Service"]
                            }
                        ]
                    },
                    {
                        "category": "Energy Accounting & ESG",
                        "features": [
                            {
                                "name": "Specific Energy Consumption (SEC) / Ton",
                                "purpose": "Normalizes energy consumption by production volume to measure true energy efficiency.",
                                "module": "Specific Energy Consumption (SEC)",
                                "inputs": ["Total Feeder kWh", "MES Finished Production Tons"],
                                "outputs": ["SEC (kWh / Ton)", "Shift Variance Graph"],
                                "dependencies": ["ERP / MES Sync"]
                            },
                            {
                                "name": "Automated ESG Scope 1 & 2 Reporting",
                                "purpose": "Generates verified greenhouse gas emission statements compliant with ISO 50001.",
                                "module": "ESG & Carbon Compliance",
                                "inputs": ["Grid kWh", "Diesel Generator Litres"],
                                "outputs": ["CO2 Equivalent Metric Tons PDF", "ESG Scorecard"],
                                "dependencies": ["Emission Factor Tables"]
                            }
                        ]
                    }
                ],
                "key_takeaways": [
                    "Proactive alert daemon provides plant engineers 10 minutes to stagger loads before penalties hit",
                    "Machine-level SEC highlights operating inefficiencies and guide equipment replacement decisions",
                    "Direct compliance reporting saves weeks of manual spreadsheet data gathering for annual audits"
                ]
            },
            "use_cases": {
                "type": "use_cases",
                "title": "Industrial Energy Scenarios & Journeys",
                "subtitle": "Plant Engineering Roles, Existing Challenges, and Digital Outcomes",
                "description": f"Real-world energy scenarios tailored for electrical and operational leadership at {company_name}.",
                "format": "scenarios",
                "scenarios": [
                    {
                        "actor": "Shift Electrical Maintenance Engineer",
                        "role_badge": "Plant Electrical",
                        "existing_problem": "Finds out about peak contract demand violations only when the utility penalty bill arrives at the end of the month.",
                        "proposed_process": "System forecasts that simultaneous compressor and furnace startups will breach contract limit in 8 minutes, alerting engineer to stagger startup.",
                        "system_interaction": "Sub-Meter → Sliding Window Algorithm → WhatsApp Push Alert → Staggered Startup",
                        "expected_outcome": "Zero peak demand penalty charges; saves ₹3.5 Lakhs annually in avoidable surcharges."
                    },
                    {
                        "actor": "Plant Operations Head",
                        "role_badge": "Operations Leadership",
                        "existing_problem": "Lacks insight into which production line is consuming disproportionate power during off-peak hours.",
                        "proposed_process": "Executive energy dashboard displays machine-level SEC and flags 4 packaging machines left idling with heater bands active.",
                        "system_interaction": "Machine Sub-Meters → Time-Series Analytics → Idle Power Waste Alert",
                        "expected_outcome": "Idle power consumption reduced by 12%; overall plant electricity expenditure lowered by 8%."
                    },
                    {
                        "actor": "Corporate Sustainability / ESG Officer",
                        "role_badge": "Corporate Compliance",
                        "existing_problem": "Spends 3 weeks manually collating utility bills and fuel receipts across facilities for annual carbon audits.",
                        "proposed_process": "1-click generation of ISO 50001-compliant Scope 1 and Scope 2 carbon footprint disclosures with traceable data lineage.",
                        "system_interaction": "Energy Telemetry Core → Carbon Conversion Engine → ESG PDF Export",
                        "expected_outcome": "Annual audit reporting time reduced from 3 weeks to 10 minutes with 100% verified data integrity."
                    }
                ],
                "key_takeaways": [
                    "Gives electrical teams actionable early warning rather than post-mortem monthly billing surprises",
                    "Provides plant management with verified machine-level cost breakdown",
                    "Eliminates manual collation errors in corporate ESG compliance filings"
                ]
            },
            "roadmap": {
                "type": "roadmap",
                "title": "Energy Management System Rollout Roadmap",
                "subtitle": "4-Stage Implementation Plan (8 Weeks to Full Optimization)",
                "description": f"Phased deployment roadmap for {company_name} installing energy sub-meters without plant downtime.",
                "format": "roadmap",
                "mermaid_code": """flowchart LR
  P1["Phase 1: Electrical SLD Audit<br/><b>Weeks 1-2</b><br/>Single Line Diagram & feeder mapping"] --> P2["Phase 2: Sub-Meter Mounting<br/><b>Weeks 3-4</b><br/>Class 0.5s meters & RS-485 bus"]
  P2 --> P3["Phase 3: Baseline Energy Profiling<br/><b>Weeks 5-6</b><br/>15-min demand & baseline capture"]
  P3 --> P4["Phase 4: Peak Shaving Go-Live<br/><b>Weeks 7-8</b><br/>Alert daemon & ESG reporting"]
  style P1 fill:#F0F4F2,stroke:#68716D,stroke-width:2px,color:#191D1B
  style P2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P4 fill:#126D65,stroke:#104E49,stroke-width:2px,color:#ffffff""",
                "phases": [
                    {
                        "phase_number": 1,
                        "name": "Electrical SLD Audit & Feeder Mapping",
                        "duration": "Weeks 1 - 2",
                        "status": "upcoming",
                        "description": "Reviewing plant Single Line Diagram (SLD), identifying critical feeders, and planning meter locations.",
                        "activities": [
                            "Audit plant Single Line Diagram (SLD) and main distribution panels (PCC/MCC)",
                            "Review utility electricity bills, contract demand limits, and tariff structures",
                            "Determine RS-485 daisy chain cable routes and gateway installation points"
                        ],
                        "deliverables": [
                            "Feeder Sub-Metering Plan",
                            "Hardware Bill of Materials",
                            "Network Architecture Diagram"
                        ],
                        "dependencies": ["Plant Single Line Diagram & electricity billing records"]
                    },
                    {
                        "phase_number": 2,
                        "name": "Sub-Meter Installation & Network Setup",
                        "duration": "Weeks 3 - 4",
                        "status": "upcoming",
                        "description": "Mounting Class 0.5s energy meters, wiring RS-485 bus, and configuring edge collector gateways.",
                        "activities": [
                            "Install split-core CTs and multifunction energy meters on feeder panels",
                            "Wire RS-485 communication bus and connect industrial edge gateways",
                            "Verify sub-second telemetry transmission to time-series database"
                        ],
                        "deliverables": [
                            "Installed Sub-Meter Network",
                            "Configured Edge Gateways",
                            "Telemetry Calibration Signoff"
                        ],
                        "dependencies": ["Phase 1 Feeder Sub-Metering Plan signoff"]
                    },
                    {
                        "phase_number": 3,
                        "name": "Baseline Profiling & Demand Forecaster Tuning",
                        "duration": "Weeks 5 - 6",
                        "status": "upcoming",
                        "description": "Recording 24/7 power demand profiles across operating shifts and calibrating penalty thresholds.",
                        "activities": [
                            "Record baseline active/reactive power consumption across all 3 shifts",
                            "Calibrate 15-minute sliding window demand forecasting algorithms",
                            "Train plant electrical engineers on WhatsApp/SMS peak alert daemon"
                        ],
                        "deliverables": [
                            "Plant Energy Baseline Profile",
                            "Configured Peak Demand Alert Rules",
                            "Electrical Team Training Signoff"
                        ],
                        "dependencies": ["Phase 2 Installed Sub-Meter Network"]
                    },
                    {
                        "phase_number": 4,
                        "name": "Peak Shaving & ESG Reporting Go-Live",
                        "duration": "Weeks 7 - 8",
                        "status": "upcoming",
                        "description": "Activating automated peak demand alerts, cost-center ERP integration, and ESG report generators.",
                        "activities": [
                            "Activate automated WhatsApp/SMS peak penalty warning service",
                            "Connect ERP cost-center ledger for automated power expense booking",
                            "Launch executive energy command center and ISO 50001 report exports"
                        ],
                        "deliverables": [
                            "Production Go-Live Certificate",
                            "Live Executive Energy Command Center",
                            "1st Monthly ESG & Carbon Audit Report"
                        ],
                        "dependencies": ["Phase 3 Baseline Verification Approval"]
                    }
                ],
                "key_takeaways": [
                    "Split-core current transformers allow installation without disconnecting main plant power cables",
                    "15-minute demand forecaster algorithm mirrors utility billing logic exactly",
                    "Initial peak shaving benefits realized within the first 30 days of activation"
                ]
            }
        }

        metrics = [
            {"label": "Peak-Demand Penalties", "value": "Zero", "change": "Guaranteed", "source": "CALems Forecasting Engine"},
            {"label": "Energy Cost Reduction", "value": "8 - 14%", "change": "Idle Reduction", "source": "Deployment Benchmark"},
            {"label": "Power Factor Maintenance", "value": "> 0.99", "change": "Unity PF", "source": "APFC Synchronization"},
            {"label": "Meter Data Reliability", "value": "99.9%", "change": "RS-485 Bus", "source": "Field Implementation Data"}
        ]

        follow_up_questions = [
            "📐 Visualize Workflow",
            "🏛️ System Architecture",
            "🌳 Explore Modules Hierarchy",
            "📦 View Features Breakdown",
            "👥 Inspect Use Cases",
            "🗺️ Implementation Roadmap"
        ]

        ai_introduction = (
            f"Based on your energy monitoring and sustainability goals for **{company_name}**, here is an interactive enterprise solution presentation "
            f"covering power sub-metering, 15-minute sliding window peak demand forecasting, power factor optimization, machine-level energy allocation, "
            f"and rollout roadmap."
        )

    # 5. GENERAL MANUFACTURING & ENTERPRISE INTEGRATION (DEFAULT)
    else:
        tabs_data = {
            "workflow": {
                "type": "workflow",
                "title": "Industrial Operations Integration & Automation Workflow",
                "subtitle": "Process Optimization & Automated System Integration",
                "description": f"Standardized operational workflow engineered for {company_name}.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph Assessment ["1. Discovery & Baseline Capture"]
    S1["Identify Plant Bottlenecks & Gaps"] --> S2["Establish Operational KPI Baselines"]
  end
  subgraph Integration ["2. Digital Integration"]
    S2 --> S3["Deploy Connected Edge Scanners / IoT"]
    S3 --> S4["Automate Data Ingestion & Validation"]
  end
  subgraph Optimization ["3. Real-Time Operations"]
    S4 --> S5["Live Shop-Floor Exception Alerts"]
    S5 --> S6["Automated ERP Reconciliation"]
  end
  subgraph Governance ["4. Analytics & Governance"]
    S6 --> S7["Executive Command Center Telemetry"]
    S7 --> S8["Continuous Process Improvement"]
  end
  style S1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style S4 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style S7 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "nodes": [
                    {"id": "S1", "label": "Bottleneck Identification", "operation": "Process mapping of plant operations", "inputs": ["Plant Audit"], "outputs": ["Gap Analysis"]},
                    {"id": "S3", "label": "Connected Edge Deployment", "operation": "Installs shop-floor data collection devices", "inputs": ["Hardware Spec"], "outputs": ["Edge Devices Active"]},
                    {"id": "S5", "label": "Real-Time Exception Alerts", "operation": "Surfaces bottleneck alerts to supervisors", "inputs": ["Live Stream"], "outputs": ["Supervisor Action"]},
                    {"id": "S7", "label": "Command Center Telemetry", "operation": "Live operational analytics for plant leadership", "inputs": ["Consolidated DB"], "outputs": ["Executive KPI View"]}
                ],
                "key_takeaways": [
                    "Replaces manual spreadsheets and paper records with automated digital workflows",
                    "Provides real-time exception visibility to supervisors before bottlenecks escalate",
                    "Ensures strict compliance with enterprise standards and statutory reporting"
                ]
            },
            "architecture": {
                "type": "architecture",
                "title": "Industrial Operations Integration Architecture",
                "subtitle": "Shop-Floor Data Connectors, Message Queue, and Enterprise ERP",
                "description": f"End-to-end integration topology for {company_name} unifying factory systems, automation pipelines, and analytics.",
                "format": "mermaid",
                "mermaid_code": """flowchart TD
  subgraph ShopFloor ["1. Factory Shop-Floor Layer"]
    F1["Machine PLCs & Sensors"]
    F2["Barcodes & Mobile Scanners"]
    F3["Operator Workstation Terminals"]
  end
  subgraph IntegrationEngine ["2. CALDIM Workflow & Integration Engine"]
    I1["Industrial MQTT / Modbus Ingestion"]
    I2["n8n / Node-RED Workflow Orchestration"]
    I3["Enterprise Message Queue (RabbitMQ)"]
    F1 --> I1
    F2 --> I2
    F3 --> I2
    I1 --> I3
    I2 --> I3
  end
  subgraph DataLayer ["3. Core Database & Storage"]
    D1["PostgreSQL Operational DB"]
    D2["Time-Series Telemetry Store"]
    I3 --> D1
    I3 --> D2
  end
  subgraph BusinessLayer ["4. Business Systems & Portals"]
    B1["Enterprise ERP (SAP / Tally)"]
    B2["Executive Operations Command Center"]
    D1 --> B1
    D1 --> B2
  end
  style I2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style D1 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#104E49
  style B2 fill:#DDF0ED,stroke:#104E49,stroke-width:2px,color:#104E49""",
                "layers": [
                    {"name": "1. Factory Shop-Floor", "badge": "Hardware", "items": ["Machine PLCs & Sensors", "Handheld Barcode Scanners", "Operator Workstations"]},
                    {"name": "2. Workflow & Integration", "badge": "Orchestration", "items": ["Industrial MQTT/Modbus Ingestion", "n8n / Event-Driven Orchestration", "Enterprise Message Queue (RabbitMQ)"]},
                    {"name": "3. Storage & Ledger", "badge": "Database", "items": ["PostgreSQL Operational DB", "Time-Series Telemetry Store", "Encrypted Backup Vault"]},
                    {"name": "4. Business Portals", "badge": "Enterprise", "items": ["Enterprise ERP (SAP / Tally / Dynamics)", "Executive Operations Command Center", "Alert & Notification Gateway"]}
                ],
                "key_takeaways": [
                    "Unifies disparate machinery protocols and handheld devices into a single secure bus",
                    "Orchestration engine handles data transformations and error retries automatically",
                    "Live bidirectional sync ensures ERP business records always reflect factory floor truth"
                ]
            },
            "modules": {
                "type": "modules",
                "title": "Industrial Integration Module Hierarchy",
                "subtitle": "Modular Architecture for Event-Driven Enterprise Automation",
                "description": "Functional architecture covering data ingestion, transformation, queue resilience, and enterprise connectors.",
                "format": "tree",
                "pillars": [
                    {
                        "id": "ingest",
                        "name": "Data Ingestion & Connectors",
                        "badge": "Input Layer",
                        "description": "Industrial protocol bridges and API webhooks.",
                        "submodules": [
                            {"name": "Industrial Protocol Gateways", "details": "Ingests Modbus, OPC-UA, MQTT, and RS-485 signals from machinery."},
                            {"name": "REST & Webhook Ingestion API", "details": "Sub-second event capture from web, mobile, and third-party SaaS services."},
                            {"name": "Batch File & CSV Ingestion", "details": "Automated SFTP poller and parser for legacy supplier challans and bank statements."}
                        ]
                    },
                    {
                        "id": "transform",
                        "name": "Transformation & Workflow Engine",
                        "badge": "Orchestration",
                        "description": "Visual data mapping, schema validation, and conditional routing.",
                        "submodules": [
                            {"name": "JSON / XML Schema Normalizer", "details": "Transforms disparate vendor formats into a standardized enterprise data model."},
                            {"name": "Conditional Logic & Rule Router", "details": "Directs payloads along approval, quarantine, or instant delivery branches."},
                            {"name": "Dead-Letter Queue (DLQ) & Retry", "details": "Guarantees zero message loss with exponential backoff retry policies."}
                        ]
                    },
                    {
                        "id": "erp",
                        "name": "Enterprise ERP Bridges",
                        "badge": "Output Connectors",
                        "description": "Pre-built connectors to enterprise financial and operational ledgers.",
                        "submodules": [
                            {"name": "SAP RFC & BAPI Connector", "details": "Native RFC integration with SAP S/4HANA and ECC modules."},
                            {"name": "Tally XML & ODBC Bridge", "details": "Bidirectional ledger posting and voucher synchronization for Tally Prime."},
                            {"name": "Custom SQL & REST Endpoints", "details": "Extensible adapters for proprietary in-house manufacturing databases."}
                        ]
                    },
                    {
                        "id": "security",
                        "name": "Security, Audit & Governance",
                        "badge": "Governance",
                        "description": "End-to-end encryption, audit logs, and operational health monitoring.",
                        "submodules": [
                            {"name": "Immutable Audit Trail", "details": "Records every message payload, timestamp, and delivery status code."},
                            {"name": "API Security & Rate Limiting", "details": "Token-based OAuth2 authentication and DoS protection for external webhooks."},
                            {"name": "Health Telemetry & Alerting", "details": "Surfaces pipeline latency and connector downtime alarms via Slack and email."}
                        ]
                    }
                ],
                "key_takeaways": [
                    "Event-driven architecture decouples shop-floor devices from enterprise ERPs",
                    "Dead-Letter Queue (DLQ) ensures transactions are never lost during ERP maintenance downtime",
                    "Visual workflow builder allows adding new connectors in hours rather than weeks"
                ]
            },
            "features": {
                "type": "features",
                "title": "Enterprise Integration Capability Breakdown",
                "subtitle": "Functional Purpose, Relevant Module, Inputs, Outputs, and Dependencies",
                "description": f"Integration and automation capabilities designed for {company_name}.",
                "format": "cards",
                "feature_groups": [
                    {
                        "category": "Ingestion & Protocols",
                        "features": [
                            {
                                "name": "Multi-Protocol Ingestion Gateway",
                                "purpose": "Standardizes raw machine signals and scanner payloads into structured JSON events.",
                                "module": "Data Ingestion & Connectors",
                                "inputs": ["Modbus / OPC-UA / MQTT Packets"],
                                "outputs": ["Normalized JSON Event Stream"],
                                "dependencies": ["Industrial Edge Hardware"]
                            },
                            {
                                "name": "Dead-Letter Queue (DLQ) Resilience",
                                "purpose": "Buffers failed transactions during destination system downtime with auto-retry.",
                                "module": "Transformation & Workflow",
                                "inputs": ["Failed Target API Deliveries"],
                                "outputs": ["Retry Queue with Backoff", "Operator Exception Notice"],
                                "dependencies": ["Redis / RabbitMQ Broker"]
                            }
                        ]
                    },
                    {
                        "category": "ERP & Business Bridges",
                        "features": [
                            {
                                "name": "SAP & Tally Bidirectional Sync",
                                "purpose": "Synchronizes inventory balances, PO statuses, and work orders in real-time.",
                                "module": "Enterprise ERP Bridges",
                                "inputs": ["Shop-Floor Transaction Event"],
                                "outputs": ["Committed ERP Voucher", "Ledger Confirmation"],
                                "dependencies": ["ERP Credentials & RFC Access"]
                            },
                            {
                                "name": "Immutable Compliance Audit Trail",
                                "purpose": "Preserves forensic records of all data movements for ISO and financial audits.",
                                "module": "Security, Audit & Governance",
                                "inputs": ["Every Event Payload"],
                                "outputs": ["Cryptographically Timestamped Log"],
                                "dependencies": ["Audit DB Vault"]
                            }
                        ]
                    }
                ],
                "key_takeaways": [
                    "Eliminates duplicate manual data entry across disconnected departments",
                    "Store-and-forward prevents operational halt during core network outages",
                    "Sub-second event routing keeps enterprise management dashboards up to date"
                ]
            },
            "use_cases": {
                "type": "use_cases",
                "title": "Integration & Operations Scenarios",
                "subtitle": "Operational Roles, Existing Friction, and Automated Digital Solutions",
                "description": f"Real-world automation scenarios for operations and IT leadership at {company_name}.",
                "format": "scenarios",
                "scenarios": [
                    {
                        "actor": "Plant Operations Manager",
                        "role_badge": "Operations Control",
                        "existing_problem": "Supervisors spend 1.5 hours at the end of each shift retyping paper production figures into Tally and Excel.",
                        "proposed_process": "Edge terminals automatically commit finished goods entries to ERP immediately upon scanner confirmation.",
                        "system_interaction": "Shop-Floor Scanner → Ingestion Gateway → ERP Bridge → Accounting Ledger",
                        "expected_outcome": "Manual data re-entry eliminated entirely (100% savings); live inventory available immediately."
                    },
                    {
                        "actor": "Enterprise IT Systems Architect",
                        "role_badge": "IT Leadership",
                        "existing_problem": "Disparate plant machinery and warehouse handhelds use incompatible protocols, requiring fragile custom scripts.",
                        "proposed_process": "Unified integration bus ingests all protocols, normalizes schemas, and buffers transactions through a resilient queue.",
                        "system_interaction": "Machine Gateways → Message Broker → Schema Normalizer → Core Database",
                        "expected_outcome": "Integration maintenance effort reduced by 70%; system reliability elevated to 99.95%."
                    }
                ],
                "key_takeaways": [
                    "Frees shift supervisors from administrative typing to focus on quality and safety",
                    "Standardizes enterprise IT architecture to accommodate new facilities seamlessly",
                    "Provides audit-ready data lineage for financial and statutory compliance"
                ]
            },
            "roadmap": {
                "type": "roadmap",
                "title": "Enterprise Integration Rollout Roadmap",
                "subtitle": "4-Stage Implementation Plan (8 Weeks to Full Go-Live)",
                "description": f"Phased integration roadmap for {company_name} ensuring reliable system synchronization.",
                "format": "roadmap",
                "mermaid_code": """flowchart LR
  P1["Phase 1: Interface Cataloging<br/><b>Weeks 1-2</b><br/>API mapping, schema & endpoints"] --> P2["Phase 2: Pipeline Development<br/><b>Weeks 3-4</b><br/>Connector build & sandbox testing"]
  P2 --> P3["Phase 3: High-Volume Stress Test<br/><b>Weeks 5-6</b><br/>Failover test & edge buffer"]
  P3 --> P4["Phase 4: Full Production Go-Live<br/><b>Weeks 7-8</b><br/>Live routing & monitoring signoff"]
  style P1 fill:#F0F4F2,stroke:#68716D,stroke-width:2px,color:#191D1B
  style P2 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P3 fill:#E8F2F0,stroke:#126D65,stroke-width:2px,color:#126D65
  style P4 fill:#126D65,stroke:#104E49,stroke-width:2px,color:#ffffff""",
                "phases": [
                    {
                        "phase_number": 1,
                        "name": "Interface & Schema Cataloging",
                        "duration": "Weeks 1 - 2",
                        "status": "upcoming",
                        "description": "Cataloging source endpoints, payload schemas, and target ERP integration specs.",
                        "activities": [
                            "Map data fields between shop-floor terminals and central ERP",
                            "Define API authentication tokens and firewall rules",
                            "Establish target transaction throughput and latency benchmarks"
                        ],
                        "deliverables": [
                            "Interface Specification Catalog",
                            "Data Dictionary & Mapping Matrix",
                            "Security & Firewall Blueprint"
                        ],
                        "dependencies": ["Client ERP API credentials & data sample"]
                    },
                    {
                        "phase_number": 2,
                        "name": "Pipeline Development & Sandbox Testing",
                        "duration": "Weeks 3 - 4",
                        "status": "upcoming",
                        "description": "Building integration pipelines, schema validators, and sandbox test harnesses.",
                        "activities": [
                            "Configure message queues and dead-letter retry handlers",
                            "Build ERP connectors and data transformation rules",
                            "Execute end-to-end sandbox payload deliveries"
                        ],
                        "deliverables": [
                            "Functional Pipeline Sandbox",
                            "Integration Test Suite",
                            "Connector Verification Signoff"
                        ],
                        "dependencies": ["Phase 1 Interface Catalog signoff"]
                    },
                    {
                        "phase_number": 3,
                        "name": "High-Volume Stress & Failover Testing",
                        "duration": "Weeks 5 - 6",
                        "status": "upcoming",
                        "description": "Subjecting pipelines to peak shift load and simulated network failure scenarios.",
                        "activities": [
                            "Simulate 5,000 transactions/minute peak factory load",
                            "Verify store-and-forward buffer under simulated network drops",
                            "Validate dead-letter queue recovery procedures"
                        ],
                        "deliverables": [
                            "Stress Test Performance Benchmark",
                            "Failover & Disaster Recovery Signoff",
                            "Operator Runbook"
                        ],
                        "dependencies": ["Phase 2 Sandbox Testing Approval"]
                    },
                    {
                        "phase_number": 4,
                        "name": "Production Routing & Monitoring Go-Live",
                        "duration": "Weeks 7 - 8",
                        "status": "upcoming",
                        "description": "Switching live transactions to integration bus with 24/7 monitoring and telemetry.",
                        "activities": [
                            "Cut over production transactions to automated integration bus",
                            "Activate real-time pipeline telemetry and anomaly alerts",
                            "Hand over administrative documentation to enterprise IT team"
                        ],
                        "deliverables": [
                            "Production Go-Live Certificate",
                            "Live Operations Monitoring Dashboard",
                            "24/7 SLA Support Agreement"
                        ],
                        "dependencies": ["Phase 3 Stress Test Approval"]
                    }
                ],
                "key_takeaways": [
                    "Sandbox testing in Phase 2 guarantees existing ERP transactions remain unaffected",
                    "Stress testing ensures pipelines effortlessly handle peak shift changeover bursts",
                    "Automated alerts immediately notify IT teams of external API connection drops"
                ]
            }
        }

        metrics = [
            {"label": "Integration Sync Latency", "value": "< 150ms", "change": "Real-time", "source": "API Gateway Telemetry"},
            {"label": "Data Delivery Reliability", "value": "99.99%", "change": "Zero Loss", "source": "DLQ Buffer Logs"},
            {"label": "Manual Re-entry Effort", "value": "Zero", "change": "-100%", "source": "Time-Motion Study"},
            {"label": "Pipeline Availability", "value": "99.95%", "change": "High SLA", "source": "Cluster Health Telemetry"}
        ]

        follow_up_questions = [
            "📐 Visualize Workflow",
            "🏛️ System Architecture",
            "🌳 Explore Modules Hierarchy",
            "📦 View Features Breakdown",
            "👥 Inspect Use Cases",
            "🗺️ Implementation Roadmap"
        ]

        ai_introduction = (
            f"Based on your operational integration requirements for **{company_name}**, here is an interactive enterprise solution presentation "
            f"covering shop-floor data ingestion, workflow orchestration, system architecture, modular hierarchy, capability breakdown, "
            f"and rollout roadmap."
        )

    # Active tab extraction
    active_spec = tabs_data.get(active_tab) or tabs_data.get('workflow') or list(tabs_data.values())[0]

    # Available tabs list
    available_tabs = ['workflow', 'architecture', 'modules', 'features', 'use_cases', 'roadmap']

    # Assemble complete spec preserving backwards compatibility
    result_spec = {
        "should_generate": True,
        "type": v_type_raw if v_type_raw in ['workflow', 'architecture', 'roadmap', 'feature_breakdown', 'use_case', 'er_diagram', 'comparison'] else active_tab,
        "active_tab": active_tab,
        "available_tabs": available_tabs,
        "tabs_data": tabs_data,
        "title": active_spec.get('title', 'Visual Enterprise Architecture'),
        "subtitle": active_spec.get('subtitle', ''),
        "description": active_spec.get('description', ''),
        "format": active_spec.get('format', 'mermaid'),
        "mermaid_code": active_spec.get('mermaid_code', ''),
        "nodes": active_spec.get('nodes', []),
        "metrics": metrics,
        "key_takeaways": active_spec.get('key_takeaways', []),
        "follow_up_questions": follow_up_questions,
        "ai_introduction": ai_introduction
    }

    # Add comparison data if comparison requested
    if v_type_raw == 'comparison':
        result_spec["format"] = "comparison_matrix"
        result_spec["comparison_data"] = [
            {"parameter": "Goods Inward Entry", "current_manual": "Manual handwritten registers; 3-5 hr delay", "caldim_proposed": "Handheld scanner scans PO barcode instantly", "impact": "Zero inward backlog & instant availability"},
            {"parameter": "Stock Location Accuracy", "current_manual": "82-86% (bins misplaced or forgotten)", "caldim_proposed": "99.8% verified 3D bin coordinate tracking", "impact": "Eliminates ghost inventory and search delays"},
            {"parameter": "Order Picking Speed", "current_manual": "18-25 mins wandering warehouse aisles", "caldim_proposed": "6-8 mins via algorithm-directed shortest path", "impact": "65% throughput increase per shift"},
            {"parameter": "Audit & Stocktake", "current_manual": "Annual plant shutdown lasting 2-3 full days", "caldim_proposed": "Continuous cycle counts without operational halt", "impact": "Prevents downtime & saves ₹4.5L/year"},
            {"parameter": "ERP Reconciliation", "current_manual": "End-of-day batch entry with frequent typos", "caldim_proposed": "Automated transactional sync via REST API", "impact": "Zero ledger drift across all 3 shifts"}
        ]

    # Add ER diagram code if requested
    if v_type_raw == 'er_diagram':
        result_spec["format"] = "mermaid"
        result_spec["mermaid_code"] = """erDiagram
  INVENTORY_ITEM ||--o{ STOCK_MOVEMENT : generates
  BIN_LOCATION ||--o{ INVENTORY_ITEM : contains
  DISPATCH_ORDER ||--|{ ORDER_ITEM : includes
  INVENTORY_ITEM ||--o{ ORDER_ITEM : fulfills
  INVENTORY_ITEM {
    string item_code PK
    string sku_name
    string category
    int quantity_on_hand
    int reorder_level
    string bin_id FK
  }
  BIN_LOCATION {
    string bin_id PK
    string aisle
    string rack_tier
    string zone
    int max_capacity
    boolean is_occupied
  }
  STOCK_MOVEMENT {
    string movement_id PK
    string item_code FK
    string movement_type
    int qty_moved
    string source_bin
    string destination_bin
    datetime logged_at
  }
  DISPATCH_ORDER {
    string order_id PK
    string customer_code
    string status
    datetime dispatch_date
  }"""

    return result_spec

