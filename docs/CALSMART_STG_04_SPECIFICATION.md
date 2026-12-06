# STG-04 — Visualization and Financial Comparison Mutation Planner

## Implementation requirements

- Implement immutable visualization and financial comparison input and proposal contracts.
- Separate visualization and financial calculations from database persistence.
- Implement pure planners that perform zero database queries and writes.
- Implement explicit proposal application functions.
- Integrate the planners into the actual AI orchestrator.
- Preserve existing visualization selection, diagrams, charts and comparison behavior.
- Ensure assistant metadata, consultation state and persisted visualization records remain consistent.
- Preserve accepted STG-01, STG-02 and STG-03 implementations.
- Do not fabricate financial values, product capabilities, ROI or savings.
- Preserve unknown financial values as unavailable rather than converting them to zero.
- Preserve existing transaction, savepoint, regeneration and session-closure protections.

## Mandatory acceptance tests

| Case | Requirement |
|---|---|
| STG04-T01 | Supported generated visualization produces the expected immutable typed proposal. |
| STG04-T02 | Workflow and process diagrams retain expected structure, content and behavior. |
| STG04-T03 | Supported chart types, data and metadata remain compatible. |
| STG04-T04 | Instrumentation proves both planners perform zero queries and writes on immutable prepared inputs. |
| STG04-T05 | Visualization, diagram and financial records remain unchanged before explicit application. |
| STG04-T06 | Proposal fields and nested collections are immutable and contain no ORM instances or lazy querysets. |
| STG04-T07 | Complete compatible synthetic inputs, including setup, operating costs, savings, ROI and payback, use documented formulas and appropriate decimal arithmetic. |
| STG04-T08 | Missing costs, savings, ROI and other unavailable values remain unknown; no invented defaults. |
| STG04-T09 | Genuine zero cost remains distinguishable from missing information. |
| STG04-T10 | Safely handle NaN, infinity, invalid numbers, incompatible currencies, inconsistent periods, zero denominators, contradictory inputs, unsupported assumptions and invalid negative values. |
| STG04-T11 | Partial product comparisons remain available, qualifying unknown capabilities, costs and integrations. |
| STG04-T12 | Visualization labels, workflows and comparison fields do not contradict validated recommendations or introduce unsupported product claims. |
| STG04-T13 | Validated proposals persist only through explicit appliers with correct conversation and consultation relationships. |
| STG04-T14 | Required visualization or comparison persistence failure rolls back authoritative business state. |
| STG04-T15 | Preserve established optional-visualization failure behavior without silently suppressing required failures, following existing business rules. |
| STG04-T16 | Actual supported orchestration invokes the planning and explicit application boundaries. |
| STG04-T17 | Assistant metadata, consultation visualization state and persisted records agree. |
| STG04-T18 | Accepted consultation, recommendation, intent and audit planners remain compatible. |

## Financial integrity

Do not reintroduce unsupported defaults: ₹2,00,000 traditional setup; ₹40,000 alternative setup; ₹4,50,000 traditional annual operating cost; ₹2,20,000 alternative annual operating cost; ₹2,30,000 annual savings; invented zero costs; or default ROI percentages. Financial estimates require explicit supporting assumptions. Missing information remains unavailable.

## Provenance and visualization closure requirements

Prepared immutable evidence must distinguish customer-provided values, approved financial documents, authorized application records, explicitly requested hypothetical values, and unsupported information. Each material input must retain its value, currency, period, source, reference where available, verification status, assumptions and limitations; derived savings, ROI and payback inherit the basis. Customer inputs are attributed rather than independently verified; hypothetical results are illustrative and must not be presented as actual pricing or guaranteed savings. Provider-written source labels do not verify data. Unrelated-product evidence, fabricated references, unsupported or mixed inputs and incompatible periods/currencies must not produce falsely confirmed results. Preserve genuine zeros and unknowns distinctly.

The shared visualization-planning boundary must enforce grounding independent of intent across titles, labels, descriptions, nodes, edges, steps, comparison cells, financial explanations and metadata. Supported content may be constructed from validated evidence. Keep supported general workflows and partial comparisons useful; qualify or remove unsupported product content or make the optional visual unavailable when it cannot be safely rendered. Product names may be repeated without confirming functionality. Keyword matching, regular expressions and model confidence alone do not establish support. Product-inquiry and general-intent, chart, diagram, secondary-field, approved-evidence, partial-comparison, no-product-evidence, metadata/persistence, actual-orchestrator and optional-failure cases require verification with synthetic fixtures. Wider assistant and report narrative grounding remains a separate release blocker.

The current transitional implementation prepares immutable financial evidence from an explicitly structured customer JSON submission (`financial_evidence` with `mode`, `facts` and `assumptions`), narrowly labelled lines in an authorized customer message, or an active approved/published product knowledge document with a `calsmart_financial_evidence` JSON object. The latter must match the validated product identity, costs, currency, period and assumptions; documents with unresolved conditions are rejected. Customer values are labelled customer-reported, and explicitly hypothetical results are labelled illustrative and are not persisted as factual comparison records. General free-form customer financial statements, conditional documents and mixed-source inputs are not interpreted. An authorization-checked adapter rejects application comparison records because their schema cannot establish eligibility. Prepared provenance is not a commit-time document-version fence.

The shared visualization planner (`apps/ai/visual_comparison_planning.py::plan_visualization_changes`) now enforces a controlled presentation schema and intent-independent claim validation across both `diagram` and optional `visual_representation`:
- Non-finite numeric values anywhere in `diagram` or `visual_representation` are rejected before schema filtering (`optional_invalid = True` for optional visuals).
- Declared `product_claims` and `capability_claims` are validated against `validated_product_fit_json` (including conditional limitations), and surrounding fields of declared-claim visuals are restricted to controlled labels or exact validated evidence.
- Controlled presentation schemas (`_CONTROLLED_NODE_KEYS`, `_CONTROLLED_EDGE_KEYS`, `_CONTROLLED_VISUAL_KEYS`) strip arbitrary unlisted nested metadata from persisted specifications.
- `_has_undeclared_product_claim` blocks undeclared references to known catalog products as well as unknown/fabricated product identifiers and indirect product-capability assertions across titles, labels, nodes, edges, descriptions, summaries, and workflow fields, while preserving legitimate general business workflows, diagrams, and charts. Unverified `recommended_approach` entries (known or unknown products) are stripped (`product_details_removed = True`) when the remaining workflow is general.
- `_has_unauthorized_financial_chart` marks optional financial charts unavailable (`optional_invalid = True`) when no authorized `FinancialMutation` or `illustrative_only` proposal backs the chart.

The existing `SolutionComparison` application record has no approved product, currency, comparison period or reliable source-eligibility fields. The authorization-checked application-record adapter (`apps/ai/financial_adapters.py::prepare_authorized_application_evidence`) checks active session/conversation ownership and returns no financial evidence even for an owned legacy record; provider-supplied record references cannot authorize a financial comparison. The customer-message adapter (`prepare_customer_statement_facts` and `prepare_customer_statement_evidence`) reads only an active authorized session's own user message, retains monthly versus annual, actual versus budget/estimated, setup versus operating, and estimated versus realized savings as `customer_reported` facts, and permits calculations only from a complete explicitly annual actual-cost statement with stated assumptions.

The narrow customer-message grammar uses one explicit line per value, for example `traditional actual annual operating cost: INR <amount>`, `alternative budget monthly operating cost: INR <amount>`, `traditional estimated setup cost: INR <amount>` or `realized monthly savings: INR <amount>`. Amounts must use the supported numeric format and an explicit three-letter uppercase currency. Calculable annual comparisons require both sides' actual setup and annual operating costs and at least one `assumption: ...` line. Additional, ambiguous or differently phrased text is not inferred. The currency format and equality are checked; this adapter does not consult an ISO currency registry or exchange rates.

## Verification and acceptance

Run all STG04-T01–T18 cases, STG-01–03 planner regressions, existing visualization and financial tests, product-inquiry and comparison tests, FIFO and queue rollback tests, equivalent focused SQLite and PostgreSQL suites, Django system and migration checks. One test may establish multiple cases. Record commands, exit codes, discovered, passed, failed and skipped counts. Update the master tracker with source changes, financial rules, a requirement-to-test matrix and the acceptance decision.

Implement STG-04 only; preserve accepted planners, business rules, existing files and regression assertions. No unrelated features, provider changes, live provider quota, real emails, commits, pushes, merges or deployments. Voice remains disabled by default; STG-02A, STG-02B and DATA-01 remain independent release requirements; ARCH-01 remains unaccepted and production NO-GO. Do not claim staged persistence, renewable leases, worker fencing or durable cross-invocation idempotency. Do not begin STG-05 in this execution.
