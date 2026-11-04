import csv
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation
from apps.proposals.models import GeneratedProposal
from apps.notifications.models import EmailNotification
from apps.recommendations.models import ProductRecommendation
from apps.staff.models import FollowUpTask, StaffAssignment

class DashboardMetricsView(APIView):
    def get(self, request):
        total_unique_visitors = Visitor.objects.count()
        total_visits = VisitorSession.objects.count()

        # Returning visitors: count visitors having > 1 session
        returning_visitors_count = Visitor.objects.annotate(sess_count=Count('sessions')).filter(sess_count__gt=1).count()
        active_sessions_count = VisitorSession.objects.filter(is_active=True).count()
        completed_consultations_count = Conversation.objects.filter(proposals__isnull=False).distinct().count()
        proposals_generated_count = GeneratedProposal.objects.count()
        emails_sent_count = EmailNotification.objects.filter(status='sent').count()

        # Industry distribution
        industry_data = {}
        for row in Visitor.objects.values('industry').annotate(count=Count('id')):
            ind = row['industry'] or 'Other'
            industry_data[ind] = row['count']

        # Product interest from recommendations
        product_interest = {}
        for row in ProductRecommendation.objects.values('product_name').annotate(count=Count('id')):
            product_interest[row['product_name']] = row['count']

        return Response({
            'total_unique_visitors': total_unique_visitors,
            'total_visits': total_visits,
            'returning_visitors_count': returning_visitors_count,
            'active_sessions_count': active_sessions_count,
            'completed_consultations_count': completed_consultations_count,
            'proposals_generated_count': proposals_generated_count,
            'emails_sent_count': emails_sent_count,
            'current_day_number': 1,
            'industry_distribution': industry_data,
            'product_interest': product_interest,
        })

class DashboardLeadsView(APIView):
    def get(self, request):
        visitors = Visitor.objects.prefetch_related('sessions', 'recommendations', 'follow_up_tasks').order_by('-created_at')
        results = []
        for v in visitors:
            recs = [r.product_name for r in v.conversations.prefetch_related('recommendations').values_list('recommendations__product_name', flat=True) if r]
            last_sess = v.sessions.order_by('-started_at').first()
            day_num = last_sess.expo_day.day_number if (last_sess and last_sess.expo_day) else 1

            # Default status & priority
            task = v.follow_up_tasks.first()
            priority = task.priority if task else ('high' if len(recs) > 0 else 'medium')
            lead_status = task.status if task else 'new'

            results.append({
                'id': str(v.id),
                'visitor_name': v.full_name,
                'company_name': v.company_name,
                'industry': v.industry,
                'designation': v.designation,
                'mobile': v.primary_mobile,
                'email': v.primary_email,
                'status': lead_status,
                'priority': priority,
                'last_visited_day': day_num,
                'visits_count': v.sessions.count(),
                'recommended_products': list(set(recs)),
                'created_at': v.created_at.strftime('%Y-%m-%d %H:%M')
            })
        return Response(results)

class UpdateLeadStatusView(APIView):
    def patch(self, request, lead_id):
        visitor = Visitor.objects.filter(id=lead_id).first()
        if not visitor:
            return Response({'error': 'Lead not found'}, status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get('status')
        new_priority = request.data.get('priority')
        notes = request.data.get('notes', '')

        task, _ = FollowUpTask.objects.get_or_create(visitor=visitor)
        if new_status:
            task.status = new_status
        if new_priority:
            task.priority = new_priority
        if notes:
            task.notes = notes
        task.save()

        return Response({'success': True, 'message': 'Lead updated successfully'})

class ExportLeadsCsvView(APIView):
    def get(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="CALDIM_Expo_Leads_Report.csv"'

        writer = csv.writer(response)
        writer.writerow(['Visitor Name', 'Company', 'Industry', 'Designation', 'Mobile', 'Email', 'Visits Count', 'Recommended Products', 'Registered Date'])

        for v in Visitor.objects.all():
            recs = list(set([r for r in v.conversations.values_list('recommendations__product_name', flat=True) if r]))
            writer.writerow([
                v.full_name,
                v.company_name,
                v.industry,
                v.designation,
                v.primary_mobile,
                v.primary_email,
                v.sessions.count(),
                "; ".join(recs),
                v.created_at.strftime('%Y-%m-%d %H:%M')
            ])

        return response

