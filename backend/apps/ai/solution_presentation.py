"""
CALDIM IntelliSolve AI — Solution Presentation Engine
Wrapper delegating to VisualizationOrchestrator for grounded, dynamic,
multi-tab enterprise visual solution presentations:
- Workflow (flowchart with operations, gates, and exception paths)
- Architecture (layered topology: User Apps -> Platform -> Business Modules -> Integration -> External Systems)
- Modules (hierarchical enterprise tree with expandable pillars and submodules)
- Features (structured capability cards with inputs, outputs, dependencies)
- Use Cases (real business scenarios with actors, root problems, and outcomes)
- Roadmap (phased implementation timeline with deliverables and milestones)
"""

from typing import Dict, Any, Optional
from apps.ai.visualization_orchestrator import VisualizationOrchestrator


def build_solution_presentation(domain: str, visual_type: str, visitor, conversation=None) -> Dict[str, Any]:
    """
    Constructs a rich, grounded, dynamic multi-tab solution presentation spec.
    Delegates to the VisualizationOrchestrator pipeline while preserving full
    backward compatibility for all callers and tests.
    """
    domain_str = (domain or '').lower()
    v_type_str = (visual_type or '').lower()

    # Determine if this is an explicit CALDIM product inquiry
    is_product_inquiry = any(p in domain_str or p in v_type_str for p in [
        'cal logistics', 'cal workforce', 'cal track', 'cal ems', 'caldim product'
    ])

    return VisualizationOrchestrator.orchestrate(
        visitor=visitor,
        conversation=conversation,
        user_message=f"{domain_str} {v_type_str}".strip(),
        stage='recommendations',
        is_product_inquiry=is_product_inquiry,
        requested_type=visual_type
    )
