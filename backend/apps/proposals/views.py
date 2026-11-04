import os
from io import BytesIO
from datetime import datetime
from django.conf import settings
from django.http import HttpResponse, FileResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from apps.conversations.models import Conversation
from apps.consultations.models import ConsultationState
from apps.recommendations.models import ProductRecommendation, SolutionComparison
from apps.proposals.models import GeneratedProposal

class GenerateProposalView(APIView):
    def post(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        visitor = conv.visitor
        state = getattr(conv, 'consultation_state', None)
        recs = conv.recommendations.all()
        comparison = conv.comparisons.first()

        problem_summary = state.core_pain_point if (state and state.core_pain_point) else f"Digital transformation and operational optimization at {visitor.company_name}."
        
        # Build solution summary
        rec_names = [r.product_name for r in recs]
        solution_title = " + ".join(rec_names) if rec_names else "CALDIM Integrated Enterprise Suite"
        
        exec_summary = f"CALDIM Engineering has prepared this tailored implementation roadmap for {visitor.full_name} and {visitor.company_name}. Based on our discovery during the PSG Alumni Expo 2026, the proposed architecture directly addresses operational bottlenecks through verified CALDIM software modules."

        caldim_fit_summary = "\n".join([f"• {r.product_name} ({r.fit_classification.replace('_', ' ').title()}): {r.rationale}" for r in recs]) or "Direct Fit with CALDIM Industrial Platforms."

        tco_val = f"₹{comparison.caldim_solution_cost:,.2f}" if comparison else "₹2,20,000 Indicative Annualized TCO"
        roi_val = f"~{comparison.estimated_roi_months} Months" if comparison else "~5 Months Payback"

        proposal = GeneratedProposal.objects.create(
            conversation=conv,
            visitor=visitor,
            title=f"CALDIM Digital Architecture Proposal — {visitor.company_name}",
            executive_summary=exec_summary,
            business_problem=problem_summary,
            proposed_solution=f"Deployment of {solution_title} configured for {visitor.industry} operations.",
            caldim_fit_summary=caldim_fit_summary,
            implementation_timeline_weeks=6,
            estimated_tco=tco_val,
            estimated_roi=roi_val
        )

        # Generate PDF File using ReportLab
        media_dir = os.path.join(settings.BASE_DIR, 'media', 'proposals')
        os.makedirs(media_dir, exist_ok=True)
        pdf_filename = f"proposal_{proposal.id}.pdf"
        pdf_path = os.path.join(media_dir, pdf_filename)

        doc = SimpleDocTemplate(pdf_path, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=22, textColor=colors.HexColor('#0b192c'), spaceAfter=8)
        subtitle_style = ParagraphStyle('SubStyle', parent=styles['Normal'], fontSize=11, textColor=colors.HexColor('#1477f0'), spaceAfter=15)
        heading_style = ParagraphStyle('H2', parent=styles['Heading2'], fontSize=14, textColor=colors.HexColor('#1e3e62'), spaceBefore=12, spaceAfter=6)
        body_style = ParagraphStyle('Body', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor('#334155'), leading=14, spaceAfter=8)

        story = []
        story.append(Paragraph("CALDIM IntelliSolve AI — Executive Proposal", title_style))
        story.append(Paragraph(f"Client: <b>{visitor.company_name}</b> | Attn: {visitor.full_name} ({visitor.designation}) | Date: {datetime.now().strftime('%B %d, %Y')}", subtitle_style))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1477f0'), spaceAfter=15))

        story.append(Paragraph("1. Executive Summary", heading_style))
        story.append(Paragraph(exec_summary, body_style))

        story.append(Paragraph("2. Operational Bottlenecks & Business Context", heading_style))
        story.append(Paragraph(f"<b>Sector:</b> {visitor.industry}<br/><b>Identified Challenge:</b> {problem_summary}", body_style))

        story.append(Paragraph("3. Recommended Solution Architecture", heading_style))
        story.append(Paragraph(f"<b>Core Solution:</b> {solution_title}<br/>{caldim_fit_summary}", body_style))

        story.append(Paragraph("4. Investment & Projected ROI", heading_style))
        table_data = [
            ['Metric', 'Estimated Value'],
            ['Total Cost of Ownership (Annualized)', tco_val],
            ['Estimated Payback Period', roi_val],
            ['Implementation Timeline', '4 - 6 Weeks Deployment']
        ]
        t = Table(table_data, colWidths=[240, 260])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0b192c')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#f8fafc'), colors.white])
        ]))
        story.append(t)
        story.append(Spacer(1, 15))

        story.append(Paragraph("5. Next Steps & Technical Engagement", heading_style))
        story.append(Paragraph("Our engineering team will follow up to conduct a technical scope review and arrange a live product demonstration. For inquiries, reach us at support@caldimengg.in.", body_style))

        doc.build(story)
        proposal.pdf_file.name = f"proposals/{pdf_filename}"
        proposal.save()

        return Response({
            'id': str(proposal.id),
            'title': proposal.title,
            'executive_summary': proposal.executive_summary,
            'business_problem': proposal.business_problem,
            'proposed_solution': proposal.proposed_solution,
            'caldim_fit_summary': proposal.caldim_fit_summary,
            'implementation_timeline_weeks': proposal.implementation_timeline_weeks,
            'estimated_tco': proposal.estimated_tco,
            'estimated_roi': proposal.estimated_roi,
            'access_token': str(proposal.access_token),
            'download_url': f"/api/v1/proposals/{proposal.id}/download/?token={proposal.access_token}"
        }, status=status.HTTP_201_CREATED)

class DownloadProposalPdfView(APIView):
    def get(self, request, proposal_id):
        token = request.query_params.get('token')
        proposal = get_object_or_404(GeneratedProposal, id=proposal_id)
        if str(proposal.access_token) != token:
            return Response({'error': 'Unauthorized access token'}, status=status.HTTP_403_FORBIDDEN)

        if not proposal.pdf_file or not os.path.exists(proposal.pdf_file.path):
            return Response({'error': 'PDF document not generated'}, status=status.HTTP_404_NOT_FOUND)

        return FileResponse(open(proposal.pdf_file.path, 'rb'), content_type='application/pdf', filename=f"CALDIM_Proposal_{proposal.visitor.company_name}.pdf")

