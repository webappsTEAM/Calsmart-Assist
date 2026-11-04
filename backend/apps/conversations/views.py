from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from apps.conversations.models import Conversation, ConversationMessage
from apps.sessions_app.models import VisitorSession
from apps.consultations.models import ConsultationState
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.diagrams.models import GeneratedDiagram
from apps.ai.service import ai_orchestrator

class CreateConversationView(APIView):
    def post(self, request):
        session_id = request.data.get('session_id')
        topic = request.data.get('topic', 'Operations Consultation')

        session = VisitorSession.objects.filter(id=session_id).first()
        if not session:
            session = VisitorSession.objects.filter(session_token=session_id).first()

        if not session:
            return Response({'error': 'Valid visitor session required'}, status=status.HTTP_400_BAD_REQUEST)

        conv = Conversation.objects.create(
            visitor=session.visitor,
            session=session,
            title=f"{topic} ({session.visitor.company_name})"
        )
        ConsultationState.objects.create(conversation=conv, current_phase='discovery')

        return Response({
            'conversation_id': str(conv.id),
            'title': conv.title
        }, status=status.HTTP_201_CREATED)

class ConversationMessagesView(APIView):
    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        messages = conv.messages.order_by('created_at')

        results = []
        for m in messages:
            msg_data = {
                'id': str(m.id),
                'role': m.role,
                'content': m.content,
                'created_at': m.created_at.isoformat(),
                'quick_replies': m.metadata.get('quick_replies', []),
                'diagram': m.metadata.get('diagram'),
                'chart': m.metadata.get('chart'),
                'recommendations': m.metadata.get('recommendations'),
                'cost_comparison': m.metadata.get('cost_comparison'),
                'context_state': m.metadata.get('context_state'),
            }
            results.append(msg_data)

        return Response(results)

    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        user_text = request.data.get('message', '').strip()
        if not user_text:
            return Response({'error': 'Message text is required'}, status=status.HTTP_400_BAD_REQUEST)

        # 1. Save user turn
        user_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='user',
            content=user_text
        )

        # 2. Invoke AI Orchestrator
        ai_turn = ai_orchestrator.process_turn(conv, user_text)

        # Extract context state from ai_turn and consultation state
        state = getattr(conv, 'consultation_state', None)
        ctx = ai_turn.get('context_state', {})
        product_fit = ai_turn.get('product_fit', {})
        
        context_state = {
            'industry': ctx.get('industry') or (state.discovered_industry if state else conv.visitor.industry),
            'current_focus': ctx.get('current_focus') or (state.current_focus if state else 'Operational Analysis'),
            'known_so_far': ctx.get('known_so_far') or (state.known_so_far if state else 'Discussing requirements'),
            'still_to_clarify': ctx.get('still_to_clarify') or (state.still_to_clarify if state else 'Operational workflow and scale'),
            'stage': ai_turn.get('stage') or (state.current_phase if state else 'discovery'),
            'product_fit_status': product_fit.get('status') or (state.product_fit_status if state else 'pending'),
            'product_fit_title': product_fit.get('title') or (state.product_fit_title if state else 'Pending discovery'),
            'product_fit_message': product_fit.get('message') or (state.product_fit_message if state else 'No product recommendation until requirements are clear.'),
        }

        # Extract attachments for this turn
        metadata = {
            'quick_replies': ai_turn.get('quick_replies', []),
            'phase': ai_turn.get('stage', 'discovery'),
            'context_state': context_state,
        }

        # Check matched products from product_fit or recommendation
        matched = product_fit.get('matched_products', [])
        if matched:
            metadata['recommendations'] = [{
                'product_name': p.get('product_name'),
                'fit_classification': p.get('fit_classification', 'direct_fit'),
                'fit_label': p.get('fit_classification', '').replace('_', ' ').title(),
                'rationale': p.get('rationale', ''),
                'evidence_points': p.get('evidence_points', []),
                'gaps': p.get('gaps', []),
                'requires_staff_review': p.get('requires_staff_review', False),
                'confidence_score': 0.95
            } for p in matched]

        # Check for diagrams
        if ai_turn.get('diagram', {}).get('should_generate'):
            diag = ai_turn['diagram']
            metadata['diagram'] = {
                'title': diag.get('title'),
                'diagram_type': diag.get('diagram_type', 'flowchart'),
                'summary': diag.get('summary', ''),
                'nodes': diag.get('nodes', []),
                'edges': diag.get('edges', [])
            }

        # Check for cost comparisons
        if ai_turn.get('cost_comparison', {}).get('should_include'):
            cost = ai_turn['cost_comparison']
            metadata['cost_comparison'] = cost
            # Also format a chart spec for visual rendering
            metadata['chart'] = {
                'title': 'Cost & Investment Analysis',
                'chart_type': 'bar',
                'primary_label': 'Traditional Manual Process',
                'secondary_label': 'CALDIM Automated Solution',
                'unit': '₹ INR',
                'data': [
                    {'label': 'Initial Setup & Hardware', 'value': 200000, 'secondary_value': cost.get('tco_breakdown', {}).get('setup', 40000)},
                    {'label': 'Annual Operational Cost', 'value': cost.get('traditional_cost', 450000), 'secondary_value': cost.get('caldim_solution_cost', 220000)},
                    {'label': 'Estimated Net Annual Savings', 'value': 0, 'secondary_value': cost.get('annual_savings', 230000)},
                ]
            }

        # 3. Save assistant message
        assistant_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='assistant',
            content=ai_turn.get('reply', 'I understand your requirements. Let me analyze the appropriate solution options.'),
            metadata=metadata
        )

        return Response({
            'id': str(assistant_msg.id),
            'role': assistant_msg.role,
            'content': assistant_msg.content,
            'created_at': assistant_msg.created_at.isoformat(),
            'quick_replies': metadata.get('quick_replies', []),
            'diagram': metadata.get('diagram'),
            'chart': metadata.get('chart'),
            'recommendations': metadata.get('recommendations'),
            'cost_comparison': metadata.get('cost_comparison'),
            'context_state': context_state,
        }, status=status.HTTP_201_CREATED)

