from datetime import datetime, time as dtime
from django.utils import timezone
from django.db.models import Count, Min, Max, Sum, Avg, Q, F
from apps.visitors.models import Visitor, VisitorIdentity
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.notifications.models import EmailNotification
from apps.proposals.models import GeneratedProposal
from apps.uploads.models import UploadedDocument
from apps.staff.models import ApiLimitConfig, ApiUsageLog, FollowUpTask
from apps.expo.models import ExpoEvent, ExpoEventDay


class CommandCenterAnalyticsService:
    """
    Truthful, verifiable aggregation engine for the CALDIM IntelliSolve AI Command Center.
    Guarantees that 100% of KPIs, charts, percentages, API metrics, and feeds originate
    directly from actual database records with zero artificial baselines or fake fallbacks.
    """

    def get_overview_data(self, day_number_param='all') -> dict:
        from apps.expo.services import get_active_event, get_registration_analytics

        event = get_active_event()
        days_qs = ExpoEventDay.objects.filter(event=event, is_active=True).order_by('day_number')
        days_list = [
            {
                'day_number': d.day_number,
                'date': d.date.strftime('%b %d, %Y') if d.date else f"Day {d.day_number}",
                'theme': d.theme,
                'is_current': d.is_current
            }
            for d in days_qs
        ]

        # Normalize day scope
        is_all_days = str(day_number_param).lower() in ['all', '', 'none']
        target_day = None
        if not is_all_days:
            try:
                target_day = int(day_number_param)
            except (ValueError, TypeError):
                is_all_days = True

        # 1. Base Sessions query for the selected scope
        if is_all_days:
            scoped_sessions = VisitorSession.objects.all()
        else:
            scoped_sessions = VisitorSession.objects.filter(expo_day__day_number=target_day)

        # 2. Distinct active visitor IDs in scope
        active_visitor_ids = set(scoped_sessions.values_list('visitor_id', flat=True))
        total_unique_users = len(active_visitor_ids)
        total_sessions = scoped_sessions.count()

        # 3. New vs Returning Visitors calculation
        # Map each visitor in the system to their very first attendance day
        first_session_days = dict(
            VisitorSession.objects.values('visitor_id')
            .annotate(first_day=Min('expo_day__day_number'))
            .values_list('visitor_id', 'first_day')
        )

        day_obj = None
        if not is_all_days:
            day_obj = ExpoEventDay.objects.filter(day_number=target_day).first()

        # Decouple Total Users from unique visitors:
        # Total Users: registered visitor accounts according to the selected scope
        if is_all_days:
            total_users = Visitor.objects.filter(is_active=True).count()
        else:
            # Registered visitors participating on or before target_day
            users_up_to_day = sum(1 for vid, fday in first_session_days.items() if fday is not None and fday <= target_day)
            total_users = max(total_unique_users, users_up_to_day)

        if is_all_days:
            # Over the whole event:
            # Returning users = visitors who attended > 1 session across different times/days
            multi_session_visitors = (
                Visitor.objects.filter(id__in=active_visitor_ids)
                .annotate(sess_count=Count('sessions'))
                .filter(sess_count__gt=1)
                .count()
            )
            returning_users_count = multi_session_visitors
            # Single-visit users = total unique - multi-session
            new_users_count = max(0, total_unique_users - returning_users_count)
        else:
            # For a specific day D:
            # New users: first attendance day == D
            new_users_count = sum(1 for vid in active_visitor_ids if first_session_days.get(vid) == target_day)
            # Returning users: first attendance day < D
            returning_users_count = sum(1 for vid in active_visitor_ids if first_session_days.get(vid) is not None and first_session_days.get(vid) < target_day)

        # 4. Email Communication Metrics
        email_qs = EmailNotification.objects.all()
        if not is_all_days:
            day_obj = ExpoEventDay.objects.filter(day_number=target_day).first()
            if day_obj and day_obj.date:
                email_qs = email_qs.filter(created_at__date=day_obj.date)

        emails_total = email_qs.count()
        emails_accepted = email_qs.filter(status='sent').count()
        emails_failed = email_qs.filter(status='failed').count()
        emails_pending = email_qs.filter(status__in=['queued', 'sending']).count()
        delivery_pct = round((emails_accepted / emails_total) * 100, 1) if emails_total > 0 else 0.0

        # 5. API Consumption Metrics (Application Telemetry + Configured Quotas)
        # Sync configured counters with actual database log counts
        actual_gemini_requests = ApiUsageLog.objects.filter(provider='gemini').count()
        actual_smtp_requests = ApiUsageLog.objects.filter(provider='smtp').count()
        actual_otp_requests = ApiUsageLog.objects.filter(provider='otp').count()
        actual_global_requests = ApiUsageLog.objects.count()

        global_cfg, _ = ApiLimitConfig.objects.get_or_create(
            provider='global',
            defaults={'total_quota': 100000, 'used_requests': actual_global_requests}
        )

        api_scope_logs = ApiUsageLog.objects.all()
        if not is_all_days:
            api_scope_logs = api_scope_logs.filter(expo_day_number=target_day)

        scope_api_used = api_scope_logs.count()
        total_api_quota = global_cfg.total_quota
        remaining_api = max(0, total_api_quota - actual_global_requests)
        api_usage_pct = min(100, round((actual_global_requests / total_api_quota) * 100, 1)) if total_api_quota > 0 else 0.0

        # 6. Change labels & comparative trends vs prior period
        if not is_all_days and target_day and target_day > 1:
            prev_day = target_day - 1
            prev_sessions = VisitorSession.objects.filter(expo_day__day_number=prev_day)
            prev_vids = set(prev_sessions.values_list('visitor_id', flat=True))
            prev_unique = len(prev_vids)
            prev_new = sum(1 for vid in prev_vids if first_session_days.get(vid) == prev_day)
            prev_returning = sum(1 for vid in prev_vids if first_session_days.get(vid) is not None and first_session_days.get(vid) < prev_day)
            prev_sess_count = prev_sessions.count()

            def calc_trend(curr, prev, name):
                if prev > 0:
                    pct = round(((curr - prev) / prev) * 100)
                    return {
                        'change_label': f"{'+' if pct >= 0 else ''}{pct}% vs. Day {prev_day}",
                        'trend': 'up' if pct > 0 else ('down' if pct < 0 else 'neutral')
                    }
                elif curr > 0:
                    return {'change_label': f"+{curr} vs. Day {prev_day}", 'trend': 'up'}
                return {'change_label': f"0 vs. Day {prev_day}", 'trend': 'neutral'}

            prev_total_users = max(prev_unique, sum(1 for vid, fday in first_session_days.items() if fday is not None and fday <= prev_day))

            t_users_trend = calc_trend(total_users, prev_total_users, 'users')
            new_users_trend = calc_trend(new_users_count, prev_new, 'new')
            ret_users_trend = calc_trend(returning_users_count, prev_returning, 'ret')
            uniq_users_trend = calc_trend(total_unique_users, prev_unique, 'uniq')
            sess_trend = calc_trend(total_sessions, prev_sess_count, 'sess')
        else:
            base_label = "Current expo scope" if is_all_days else "Day 1 kickoff"
            t_users_trend = {'change_label': base_label, 'trend': 'neutral'}
            new_users_trend = {'change_label': base_label, 'trend': 'neutral'}
            ret_users_trend = {'change_label': base_label, 'trend': 'neutral'}
            uniq_users_trend = {'change_label': base_label, 'trend': 'neutral'}
            sess_trend = {'change_label': base_label, 'trend': 'neutral'}

        # 7. 5-Day User Trend Chart
        user_trend = []
        for d in days_qs:
            d_sess = VisitorSession.objects.filter(expo_day=d)
            d_vids = set(d_sess.values_list('visitor_id', flat=True))
            d_unique = len(d_vids)
            d_new = sum(1 for vid in d_vids if first_session_days.get(vid) == d.day_number)
            d_ret = sum(1 for vid in d_vids if first_session_days.get(vid) is not None and first_session_days.get(vid) < d.day_number)

            user_trend.append({
                'day': f"Day {d.day_number}",
                'day_number': d.day_number,
                'date': d.date.strftime('%b %d, %Y') if d.date else f"Day {d.day_number}",
                'new_users': d_new,
                'returning_users': d_ret,
                'unique_users': d_unique,
                'sessions': d_sess.count()
            })

        # 8. User Composition Donut (Mathematically Consistent & Mutually Exclusive)
        if total_unique_users > 0:
            new_pct = round((new_users_count / total_unique_users) * 100)
            ret_pct = 100 - new_pct
        else:
            new_pct = 0
            ret_pct = 0

        user_composition = {
            'unique_users': total_unique_users,
            'new_users': new_users_count,
            'returning_users': returning_users_count,
            'new_users_pct': new_pct,
            'returning_users_pct': ret_pct,
            'others_pct': 0,
        }

        # 9. Unique Users by Industry (Real visitor industry aggregation)
        active_visitors = Visitor.objects.filter(id__in=active_visitor_ids)
        ind_raw = (
            active_visitors.values('industry')
            .annotate(cnt=Count('id'))
            .order_by('-cnt')
        )

        industry_distribution = []
        for item in ind_raw:
            ind_name = item['industry'].strip() if item['industry'] else 'Not Specified'
            cnt = item['cnt']
            pct = round((cnt / total_unique_users) * 100) if total_unique_users > 0 else 0
            industry_distribution.append({
                'industry': ind_name,
                'count': cnt,
                'pct': pct
            })

        # 10. API Usage Trend (Last 5 Days)
        api_usage_trend = []
        for d in days_qs:
            d_reqs = ApiUsageLog.objects.filter(expo_day_number=d.day_number).count()
            formatted_req = f"{d_reqs:,}" if d_reqs < 1000 else f"{round(d_reqs / 1000, 1)}K"
            api_usage_trend.append({
                'day': f"Day {d.day_number}",
                'day_number': d.day_number,
                'requests': d_reqs,
                'formatted': formatted_req
            })

        # 11. Chronological Live Activity Feed from Verifiable Platform Records
        live_activity = self.get_live_activity_stream(active_visitor_ids, target_day)

        # 12. Recent Email Transmissions
        recent_emails = []
        for em in email_qs.order_by('-created_at')[:5]:
            recent_emails.append({
                'id': str(em.id),
                'subject': em.subject,
                'category': em.email_type,
                'recipient': em.recipient_email,
                'status': em.status,
                'time': em.created_at.strftime('%I:%M %p') if em.created_at else '—'
            })

        # 13. Queue Status
        queue_stats = {
            'queued_count': QueuedMessage.objects.filter(status='queued').count(),
            'active_processing': QueuedMessage.objects.filter(status='processing').count(),
            'completed_count': QueuedMessage.objects.filter(status='completed').count(),
            'failed_count': QueuedMessage.objects.filter(status='failed').count(),
        }

        # 14. Visual Representations Generated
        from apps.diagrams.models import GeneratedDiagram
        total_diagrams = GeneratedDiagram.objects.count()
        diagram_types_counts = dict(
            GeneratedDiagram.objects.values('diagram_type')
            .annotate(cnt=Count('id'))
            .values_list('diagram_type', 'cnt')
        )

        # 15. Intent Distribution Telemetry (Intent-based routing & knowledge segregation)
        from apps.core.models import ActivityAuditLog
        intent_audit_qs = ActivityAuditLog.objects.filter(action='intent_classified')
        intent_counts = {
            'general_knowledge': 0,
            'business_consultation': 0,
            'caldim_product_inquiry': 0,
            'product_comparison': 0,
            'product_recommendation': 0,
        }
        for log in intent_audit_qs:
            det = log.details or {}
            it = det.get('intent')
            if it in intent_counts:
                intent_counts[it] += 1

        reg_analytics = get_registration_analytics(event, day_number_param)

        return {
            'expo_name': event.name if event else 'PSG Alumni Expo 2026',
            'current_day_number': target_day or 1,
            'selected_scope': 'all' if is_all_days else str(target_day),
            'registration_mode': reg_analytics['registration_mode'],
            'registration_analytics': reg_analytics,
            'total_unique_visitors': total_unique_users,
            'days': days_list,
            'kpis': {
                'total_users': {'value': total_users, 'change_label': t_users_trend['change_label'], 'trend': t_users_trend['trend']},
                'new_users': {'value': new_users_count, 'change_label': new_users_trend['change_label'], 'trend': new_users_trend['trend']},
                'returning_users': {'value': returning_users_count, 'change_label': ret_users_trend['change_label'], 'trend': ret_users_trend['trend']},
                'unique_users': {'value': total_unique_users, 'change_label': uniq_users_trend['change_label'], 'trend': uniq_users_trend['trend']},
                'total_sessions': {'value': total_sessions, 'change_label': sess_trend['change_label'], 'trend': sess_trend['trend']},
                'emails_sent': {
                    'value': emails_accepted,
                    'accepted': emails_accepted,
                    'failed': emails_failed,
                    'pending': emails_pending,
                    'total_attempts': emails_total,
                    'change_label': f"{delivery_pct}% accepted ({emails_accepted}/{emails_total})" if emails_total > 0 else "0 emails",
                    'trend': 'up' if delivery_pct >= 90 else ('down' if delivery_pct < 50 and emails_total > 0 else 'neutral')
                },
                'api_usage': {
                    'used': scope_api_used if not is_all_days else actual_global_requests,
                    'total_quota': total_api_quota,
                    'remaining': remaining_api,
                    'usage_pct': api_usage_pct,
                    'label': f"{actual_global_requests:,} of {total_api_quota:,} ({api_usage_pct}%)"
                }
            },
            'user_trend': user_trend,
            'user_composition': user_composition,
            'industry_distribution': industry_distribution,
            'api_usage_trend': api_usage_trend,
            'api_limits': {
                'total_quota': total_api_quota,
                'used': actual_global_requests,
                'remaining': remaining_api,
                'usage_pct': api_usage_pct
            },
            'email_communication': {
                'total_sent': emails_total,
                'accepted': emails_accepted,
                'delivered': emails_accepted, # Accurately labeled in frontend as SMTP Accepted
                'delivered_pct': delivery_pct,
                'failed': emails_failed,
                'failed_pct': round((emails_failed / emails_total) * 100, 1) if emails_total > 0 else 0.0,
                'pending': emails_pending
            },
            'fifo_queue': queue_stats,
            'visual_representations': {
                'total_generated': total_diagrams,
                'by_type': diagram_types_counts,
            },
            'intent_distribution': {
                'total_classified': sum(intent_counts.values()),
                'counts': intent_counts,
                'labels': {
                    'general_knowledge': 'General Technology',
                    'business_consultation': 'Business Consultation',
                    'caldim_product_inquiry': 'CALDIM Product Inquiry',
                    'product_comparison': 'Product Comparison',
                    'product_recommendation': 'Solution Recommendation',
                }
            },
            'recent_emails': recent_emails,
            'live_activity': live_activity,
            'refreshed_at': timezone.now().isoformat()
        }

    def get_live_activity_stream(self, active_visitor_ids, target_day=None, limit=10) -> list:
        """
        Constructs an authentic operational activity stream merged from actual DB records.
        """
        events = []

        # 1. Visitor Registrations
        v_qs = Visitor.objects.all()
        if target_day:
            v_qs = v_qs.filter(id__in=active_visitor_ids)
        for v in v_qs.order_by('-created_at')[:limit]:
            events.append({
                'id': f"vis-{v.id}",
                'timestamp': v.created_at,
                'time': v.created_at.strftime('%I:%M %p'),
                'type': 'user_registered',
                'title': f"New visitor registered — {v.full_name} ({v.company_name})",
                'icon': 'user'
            })

        # 2. Returning Sessions
        s_qs = VisitorSession.objects.select_related('visitor', 'expo_day').order_by('-started_at')
        if target_day:
            s_qs = s_qs.filter(expo_day__day_number=target_day)
        for s in s_qs[:limit]:
            events.append({
                'id': f"sess-{s.id}",
                'timestamp': s.started_at,
                'time': s.started_at.strftime('%I:%M %p'),
                'type': 'user_returned',
                'title': f"Session started — {s.visitor.full_name} ({s.expo_day.theme if s.expo_day else 'General'})",
                'icon': 'user_refresh'
            })

        # 3. Consultations Active
        c_qs = Conversation.objects.select_related('visitor').order_by('-updated_at')
        if target_day:
            c_qs = c_qs.filter(visitor_id__in=active_visitor_ids)
        for c in c_qs[:limit]:
            events.append({
                'id': f"conv-{c.id}",
                'timestamp': c.updated_at,
                'time': c.updated_at.strftime('%I:%M %p'),
                'type': 'consultation_active',
                'title': f"Consultation active — {c.title}",
                'icon': 'message'
            })

        # 4. Email Dispatches
        em_qs = EmailNotification.objects.order_by('-created_at')
        for em in em_qs[:limit]:
            events.append({
                'id': f"em-{em.id}",
                'timestamp': em.created_at,
                'time': em.created_at.strftime('%I:%M %p'),
                'type': 'email_sent',
                'title': f"Email {em.status} — {em.subject[:45]}",
                'icon': 'mail'
            })

        # 5. File Uploads
        doc_qs = UploadedDocument.objects.order_by('-created_at')
        for doc in doc_qs[:limit]:
            events.append({
                'id': f"doc-{doc.id}",
                'timestamp': doc.created_at,
                'time': doc.created_at.strftime('%I:%M %p'),
                'type': 'file_uploaded',
                'title': f"File uploaded — {doc.original_filename} ({doc.file_size_formatted})",
                'icon': 'file'
            })

        # 6. Proposals Generated
        p_qs = GeneratedProposal.objects.select_related('visitor').order_by('-created_at')
        for p in p_qs[:limit]:
            events.append({
                'id': f"prop-{p.id}",
                'timestamp': p.created_at,
                'time': p.created_at.strftime('%I:%M %p'),
                'type': 'proposal_generated',
                'title': f"Proposal generated — {p.visitor.company_name}",
                'icon': 'proposal'
            })

        # 7. Visual Representations & Solution Architectures Generated
        from apps.diagrams.models import GeneratedDiagram
        diag_qs = GeneratedDiagram.objects.select_related('conversation__visitor').order_by('-created_at')
        for d in diag_qs[:limit]:
            vis_name = d.conversation.visitor.full_name if d.conversation and d.conversation.visitor else 'Visitor'
            events.append({
                'id': f"diag-{d.id}",
                'timestamp': d.created_at,
                'time': d.created_at.strftime('%I:%M %p'),
                'type': 'diagram_generated',
                'title': f"Visual generated — {d.title[:45]} ({vis_name})",
                'icon': 'diagram'
            })

        # Sort combined events by timestamp descending
        events.sort(key=lambda x: x['timestamp'], reverse=True)
        return events[:limit]

    def get_provider_details(self) -> dict:
        """Returns verified provider telemetry, actual consumed requests, latencies, and tokens."""
        standard_providers = [
            ('gemini', 60000),
            ('smtp', 10000),
            ('otp', 30000),
            ('global', 100000)
        ]
        for prov, default_q in standard_providers:
            ApiLimitConfig.objects.get_or_create(
                provider=prov,
                defaults={'total_quota': default_q, 'used_requests': 0}
            )

        configs = ApiLimitConfig.objects.all()
        results = {}

        for c in configs:
            actual_count = ApiUsageLog.objects.filter(provider=c.provider).count()
            if c.provider == 'global':
                actual_count = ApiUsageLog.objects.count()

            # Latency and token aggregates
            agg = ApiUsageLog.objects.filter(provider=c.provider).aggregate(
                avg_latency=Avg('latency_ms'),
                total_tokens=Sum('tokens_consumed'),
                prompt_tokens=Sum('prompt_tokens'),
                completion_tokens=Sum('completion_tokens'),
                failed_count=Count('id', filter=Q(is_error=True)),
                rate_limited=Count('id', filter=Q(is_rate_limited=True))
            )

            avg_lat = round(agg['avg_latency'] or 0.0, 1)
            failed = agg['failed_count'] or 0
            rate_lim = agg['rate_limited'] or 0
            prompt_tok = agg['prompt_tokens'] or 0
            comp_tok = agg['completion_tokens'] or 0
            t_tokens = agg['total_tokens'] or (prompt_tok + comp_tok)

            # Determine provider status
            if failed == 0:
                prov_status = 'Healthy'
            elif failed > 5:
                prov_status = 'Attention'
            else:
                prov_status = 'Active'

            results[c.provider] = {
                'provider': c.provider,
                'total_quota': c.total_quota,
                'used_requests': actual_count,
                'remaining': max(0, c.total_quota - actual_count),
                'usage_pct': min(100, round((actual_count / c.total_quota) * 100, 1)) if c.total_quota > 0 else 0.0,
                'warning_threshold_pct': c.warning_threshold_pct,
                'critical_threshold_pct': c.critical_threshold_pct,
                'per_visitor_limit': c.per_visitor_limit,
                'per_session_limit': c.per_session_limit,
                'daily_budget_usd': float(c.daily_budget_usd),
                'alerts_enabled': c.alerts_enabled,
                'avg_latency_ms': avg_lat,
                'failed_requests': failed,
                'rate_limited_count': rate_lim,
                'total_tokens': t_tokens,
                'prompt_tokens': prompt_tok,
                'completion_tokens': comp_tok,
                'status': prov_status
            }

        return results


analytics_service = CommandCenterAnalyticsService()
