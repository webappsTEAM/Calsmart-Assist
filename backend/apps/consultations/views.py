from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from apps.conversations.models import Conversation
from apps.conversations.views import check_conversation_ownership
from apps.consultations.models import ConsultationState, DiagnosticFinding, PainPoint, ExtractedBusinessField, IntentClassificationRecord

class ConsultationStateView(APIView):
    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)
        state, _ = ConsultationState.objects.get_or_create(conversation=conv)
        findings = conv.findings.all()
        pain_points = conv.pain_points.all()
        latest_intent = IntentClassificationRecord.objects.filter(conversation=conv).order_by('-created_at').first()
        current_extracted = ExtractedBusinessField.objects.filter(conversation=conv, is_current=True).order_by('field_name')

        return Response({
            'id': str(state.id),
            'conversation_id': str(conv.id),
            'current_phase': state.current_phase,
            'discovered_industry': state.discovered_industry,
            'current_focus': state.current_focus,
            'known_so_far': state.known_so_far,
            'still_to_clarify': state.still_to_clarify,
            'product_fit_status': state.product_fit_status,
            'product_fit_title': state.product_fit_title,
            'product_fit_message': state.product_fit_message,
            'core_pain_point': state.core_pain_point,
            'root_cause': state.root_cause,
            'facts': state.facts,
            'hypotheses': state.hypotheses,
            'unknowns': state.unknowns,
            'pending_questions': state.pending_questions,
            'implementation_roadmap': state.implementation_roadmap or [],
            'business_domain': state.business_domain,
            'primary_problem': state.primary_problem,
            'user_requirements': state.user_requirements or [],
            'identified_constraints': state.identified_constraints or [],
            'proposed_solution': state.proposed_solution,
            'functional_modules': state.functional_modules or [],
            'selected_product': state.selected_product,
            'selected_visualization': state.selected_visualization,
            'generated_visualizations': state.generated_visualizations or [],
            'active_roadmap_phase': state.active_roadmap_phase,
            'unresolved_questions': state.unresolved_questions or [],
            'conversation_summary': state.conversation_summary,
            'consultation_context': state.to_context_dict(),
            'findings': [{
                'id': str(f.id),
                'finding_type': f.finding_type,
                'title': f.title,
                'description': f.description,
                'confidence': f.confidence
            } for f in findings],
            'pain_points': [{
                'id': str(p.id),
                'description': p.description,
                'severity': p.severity,
                'frequency': p.frequency,
                'business_impact': p.business_impact
            } for p in pain_points],
            'visitor_category': conv.visitor.visitor_category,
            'visitor_mode': conv.visitor.visitor_mode,
            'email_verification_status': conv.visitor.email_verification_status,
            'follow_up_offer_state': conv.follow_up_offer_state,
            'completion_state': conv.completion_state,
            'visitor_intent': {
                'visitor_intent': latest_intent.visitor_intent,
                'visitor_role_hypothesis': latest_intent.visitor_role_hypothesis,
                'confidence_score': latest_intent.confidence_score,
                'confidence_band': latest_intent.confidence_band,
                'supporting_evidence': latest_intent.supporting_evidence,
                'business_relevance_score': latest_intent.business_relevance_score,
                'needs_clarification': latest_intent.needs_clarification,
                'clarification_question': latest_intent.clarification_question,
            } if latest_intent else None,
            'extracted_fields': [{
                'field_name': ef.field_name,
                'field_value': ef.field_value,
                'provenance': ef.provenance,
                'confidence': ef.confidence,
                'verified_status': ef.verified_status,
                'version': ef.version,
                'updated_at': ef.updated_at.isoformat(),
            } for ef in current_extracted],
        })

    def patch(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)
        state, _ = ConsultationState.objects.get_or_create(conversation=conv)

        editable_fields = [
            'discovered_industry', 'current_focus', 'known_so_far', 
            'still_to_clarify', 'current_phase', 'product_fit_status', 
            'product_fit_title', 'product_fit_message', 'implementation_roadmap',
            'business_domain', 'primary_problem', 'user_requirements',
            'identified_constraints', 'proposed_solution', 'functional_modules',
            'selected_product', 'selected_visualization', 'generated_visualizations',
            'active_roadmap_phase', 'unresolved_questions', 'conversation_summary'
        ]

        for field in editable_fields:
            if field in request.data:
                setattr(state, field, request.data[field])

        state.save()
        return self.get(request, conversation_id)

