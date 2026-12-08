import base64
import html
import logging
import os
import shutil
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

logger = logging.getLogger(__name__)


def _find_caldim_logo_path() -> Optional[str]:
    base_dir = Path(settings.BASE_DIR).parent
    candidates = [
        base_dir / 'frontend' / 'src' / 'assets' / 'caldim_logo_dark.png',
        base_dir / 'frontend' / 'public' / 'caldim_logo_dark.png',
        Path(settings.BASE_DIR) / 'staticfiles' / 'caldim_logo_dark.png',
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def _get_logo_data_uri(custom_logo_url: str = '') -> str:
    custom = (custom_logo_url or '').strip()
    if custom.startswith(('https://', 'http://', 'data:image/')):
        return custom
    logo_path = _find_caldim_logo_path()
    if logo_path:
        try:
            with open(logo_path, 'rb') as fh:
                b64 = base64.b64encode(fh.read()).decode('ascii')
            return f"data:image/png;base64,{b64}"
        except Exception:
            pass
    return ''


def _find_chromium_binary() -> Optional[str]:
    env_bin = os.getenv('CHROMIUM_PDF_BINARY', '').strip()
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    candidates = [
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
        shutil.which('google-chrome') or '',
        shutil.which('chromium') or '',
        shutil.which('chromium-browser') or '',
        shutil.which('chrome') or '',
        shutil.which('msedge') or '',
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def _register_reportlab_unicode_font() -> str:
    """Registers Nirmala/DejaVu Unicode TTFont if installed for ReportLab fallback."""
    font_name = 'Helvetica'
    candidates = [
        ('CaldimUnicode', r'C:\Windows\Fonts\Nirmala.ttc'),
        ('CaldimUnicode', '/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf'),
        ('CaldimUnicode', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
    ]
    for name, path in candidates:
        if os.path.isfile(path):
            try:
                if name not in pdfmetrics.getRegisteredFontNames():
                    if path.lower().endswith('.ttc'):
                        pdfmetrics.registerFont(TTFont(name, path, subfontIndex=0))
                    else:
                        pdfmetrics.registerFont(TTFont(name, path))
                return name
            except Exception as exc:
                logger.warning(f"Could not register Unicode font {path}: {exc}")
    return font_name


def build_consultation_report_html(
    report: Dict[str, Any],
    meta: Dict[str, Any],
    uploaded_docs: List[Any],
    config: Any,
    retention_notice: str,
) -> str:
    """Builds semantic, escaped A4 HTML for complex-script HarfBuzz PDF rendering & previews."""
    vis = getattr(config, 'section_visibility', None) or {}
    show_summary = vis.get('summary', True)
    show_problems = vis.get('problem_statements', True)
    show_solutions = vis.get('suggested_solutions', True)
    show_products = vis.get('available_products', True)
    show_doc_privacy = vis.get('document_privacy', True)

    logo_uri = _get_logo_data_uri(getattr(config, 'logo_url', ''))
    brand = html.escape(getattr(config, 'company_branding', 'CAL SmartAssist') or 'CAL SmartAssist')
    title = html.escape(getattr(config, 'report_title', 'Business Consultation Report') or 'Business Consultation Report')
    website = (getattr(config, 'company_website', 'https://caldimproducts.com/') or 'https://caldimproducts.com/').strip()
    if not website.startswith(('http://', 'https://')):
        website = 'https://caldimproducts.com/'
    website_esc = html.escape(website)
    support_email = (getattr(config, 'support_contact', '') or 'support@caldimengg.in').strip() or 'support@caldimengg.in'
    support_email_esc = html.escape(support_email)
    footer_note = html.escape(
        getattr(config, 'pdf_footer_text', '')
        or 'Confidential — Advisory AI consultation report. Validate recommendations with CALDIM engineering prior to implementation.'
    )

    summary = report.get('consultation_summary') or {}
    problems = report.get('problem_statements') or []
    solutions = report.get('suggested_solutions') or []
    products = report.get('recommended_products') or []
    doc_findings = report.get('document_findings') or summary.get('document_findings') or []

    def li_list(items: List[str]) -> str:
        valid = [html.escape(str(x)) for x in (items or []) if str(x or '').strip()]
        if not valid:
            return ''
        return '<ul>' + ''.join(f'<li>{v}</li>' for v in valid) + '</ul>'

    sections_html: List[str] = []

    # Section 1 — Summary of the Chat
    if show_summary:
        s1_parts = []
        if summary.get('purpose'):
            s1_parts.append(f"<p><strong>Purpose:</strong> {html.escape(summary['purpose'])}</p>")
        if summary.get('executive_overview'):
            s1_parts.append(f"<p>{html.escape(summary['executive_overview'])}</p>")
        if summary.get('business_requirements'):
            s1_parts.append(f"<h4>Business Requirements</h4>{li_list(summary['business_requirements'])}")
        if summary.get('objectives'):
            s1_parts.append(f"<h4>Objectives</h4>{li_list(summary['objectives'])}")
        if summary.get('key_discussion_points'):
            s1_parts.append(f"<h4>Key Discussion Points</h4>{li_list(summary['key_discussion_points'])}")
        if uploaded_docs and doc_findings:
            s1_parts.append(f"<h4>Findings from Uploaded Documents</h4>{li_list(doc_findings)}")
        if s1_parts:
            sections_html.append(
                "<section class='sec'>"
                "<h2>1. Summary of the Chat</h2>"
                + "".join(s1_parts) +
                "</section>"
            )

    # Section 2 — Identified Problem Statements (Omit automatically when none exist!)
    if show_problems and problems:
        prob_cards = []
        for p in problems:
            src_label = 'Visitor-Stated Problem' if p.get('source_type') == 'visitor_stated' else 'AI-Observed Observation'
            badge_cls = 'badge-visitor' if p.get('source_type') == 'visitor_stated' else 'badge-ai'
            inner = [
                f"<div class='card-head'><span class='pid'>{html.escape(p.get('problem_id', 'PROB'))}</span> "
                f"<strong>{html.escape(p.get('title', 'Operational Challenge'))}</strong>"
                f"<span class='badge {badge_cls}'>{src_label}</span></div>",
                f"<p>{html.escape(p.get('description', ''))}</p>",
            ]
            if p.get('existing_challenges'):
                inner.append(f"<div class='sub'><strong>Existing Challenges:</strong>{li_list(p['existing_challenges'])}</div>")
            if p.get('business_impact'):
                inner.append(f"<p class='sub'><strong>Business Impact:</strong> {html.escape(p['business_impact'])}</p>")
            if p.get('visitor_expectations'):
                inner.append(f"<div class='sub'><strong>Visitor Expectations:</strong>{li_list(p['visitor_expectations'])}</div>")
            if p.get('constraints'):
                inner.append(f"<div class='sub'><strong>Constraints:</strong>{li_list(p['constraints'])}</div>")
            prob_cards.append("<div class='card avoid-break'>" + "".join(inner) + "</div>")
        sections_html.append(
            "<section class='sec'><h2>2. Identified Problem Statements</h2>" + "".join(prob_cards) + "</section>"
        )

    # Section 3 — Suggested Solutions (Problem-to-Solution Mapping Table)
    if show_solutions and solutions:
        sec_num = '3' if (show_problems and problems) else '2'
        rows_html = []
        for sol in solutions:
            pid_esc = html.escape(sol.get('problem_id', 'ADVISORY'))
            sol_title = html.escape(sol.get('recommended_solution', ''))
            approach = html.escape(sol.get('approach_explanation', ''))
            benefits = li_list(sol.get('expected_benefits') or [])
            impl = html.escape(sol.get('implementation_approach') or '')
            limits = li_list(sol.get('limitations_prerequisites') or [])
            details_block = f"<strong>{sol_title}</strong><p>{approach}</p>"
            if impl:
                details_block += f"<p class='mini'><strong>Implementation Approach:</strong> {impl}</p>"
            if limits:
                details_block += f"<div class='mini'><strong>Prerequisites &amp; Limitations:</strong>{limits}</div>"
            rows_html.append(
                "<tr class='avoid-break'>"
                f"<td class='col-id'>{pid_esc}</td>"
                f"<td class='col-sol'>{details_block}</td>"
                f"<td class='col-ben'>{benefits or 'Operational clarity and process standardization'}</td>"
                "</tr>"
            )
        sections_html.append(
            f"<section class='sec'><h2>{sec_num}. Suggested Solutions</h2>"
            "<table class='sol-table'><thead><tr>"
            "<th>Problem Ref</th><th>Recommended Solution &amp; Approach</th><th>Expected Business Benefits</th>"
            "</tr></thead><tbody>" + "".join(rows_html) + "</tbody></table></section>"
        )

    solution = report.get('solution_consultation') or {}
    if solution.get('requirements'):
        parts = []
        for label, values in (('Your Requirements', solution.get('requirements')),
                              ('Optional Areas to Consider', solution.get('optional_areas')),
                              ('Integrations Requested', solution.get('integrations')),
                              ('Common Challenges', solution.get('problems')),
                              ('Proposed Modules', solution.get('modules')),
                              ('Proposed Workflow (not a documented product workflow)', solution.get('proposed_workflow'))):
            if values:
                parts.append(f"<h4>{html.escape(label)}</h4>{li_list(values)}")
        if solution.get('proposed_solution'):
            parts.append(f"<p>{html.escape(solution['proposed_solution'])}</p>")
        sections_html.append(
            "<section class='sec'>"
            f"<h2>{len(sections_html) + 1}. Requirements &amp; Proposed Solution</h2>"
            + ''.join(parts) + "</section>")

    # Section 4 — CALDIM's Available Products
    if show_products:
        sec_num = str(len(sections_html) + 1)
        if products:
            prod_blocks = []
            for rp in products:
                pname = html.escape(rp.get('product_name', 'CALDIM Platform'))
                pdesc = html.escape(rp.get('verified_description', ''))
                purl = rp.get('website_url') or website
                if not str(purl).startswith(('http://', 'https://')):
                    purl = website
                purl_esc = html.escape(purl)
                pfeats = li_list(rp.get('relevant_features') or [])
                pprob = html.escape(rp.get('addresses_problem_id') or '')
                phelps = html.escape(rp.get('how_it_helps') or '')

                block = [
                    f"<div class='card prod-card avoid-break'><div class='card-head'><strong>{pname}</strong>"
                    + (f"<span class='pid'>{pprob}</span>" if pprob else '')
                    + "</div>",
                    f"<p>{pdesc}</p>",
                ]
                if rp.get('suitability'):
                    block.append(f"<p><strong>Suitability:</strong> {html.escape(rp['suitability'])}</p>")
                if phelps:
                    block.append(f"<p><strong>How It Addresses Your Requirements:</strong> {phelps}</p>")
                if rp.get('missing'):
                    block.append("<p><strong>Still to confirm:</strong></p>" + li_list(rp['missing'][:4]))
                if pfeats:
                    block.append(f"<div class='sub'><strong>Verified Available Capabilities:</strong>{pfeats}</div>")
                block.append(f"<p class='link-row'>Official Product Page: <a href='{purl_esc}'>{purl_esc}</a></p></div>")
                prod_blocks.append("".join(block))
            sections_html.append(
                f"<section class='sec'><h2>{sec_num}. CALDIM's Available Products</h2>"
                + "".join(prod_blocks)
                + f"<p class='portal-note'>Explore all approved platforms at <a href='{website_esc}'>{website_esc}</a>.</p>"
                "</section>"
            )
        else:
            sections_html.append(
                f"<section class='sec'><h2>{sec_num}. CALDIM's Available Products</h2>"
                "<div class='card'><p><strong>No directly matching CALDIM product was identified for the discussed requirements.</strong></p>"
                f"<p class='portal-note'>Learn more about CALDIM engineering services and platforms at <a href='{website_esc}'>{website_esc}</a>.</p>"
                "</div></section>"
            )

    # Products explored in product-specific chats (deterministic, grouped per product)
    explored = report.get('products_explored') or []
    if explored:
        sec_num = str(len(sections_html) + 1)
        blocks = []
        for item in explored:
            head = html.escape(item.get('product_name', ''))
            cat = html.escape(item.get('category', ''))
            parts = [f"<div class='card prod-card avoid-break'><div class='card-head'><strong>Product Explored: {head}</strong>"
                     + (f"<span class='pid'>{cat}</span>" if cat else '') + "</div>"]
            if item.get('questions'):
                parts.append(f"<div class='sub'><strong>Questions Asked:</strong>{li_list(item['questions'])}</div>")
            if item.get('visitor_requirements'):
                parts.append(f"<div class='sub'><strong>Your Requirements:</strong>{li_list(item['visitor_requirements'])}</div>")
            if item.get('documented_information'):
                parts.append(f"<div class='sub'><strong>Documented Information:</strong>{li_list(item['documented_information'])}</div>")
            if item.get('limitations'):
                parts.append(f"<div class='sub'><strong>Limitations:</strong>{li_list(item['limitations'])}</div>")
            if item.get('suitability'):
                parts.append(f"<p class='mini'><strong>Suitability:</strong> {html.escape(item['suitability'])}</p>")
            blocks.append(''.join(parts) + '</div>')
        general_note = ("<p class='mini'>Your general consultation is summarised in the sections above.</p>"
                        if report.get('includes_general_consultation') else '')
        sections_html.append(f"<section class='sec'><h2>{sec_num}. Products Explored</h2>" + ''.join(blocks)
                             + general_note + "</section>")

    # Next steps follow the admin section visibility switch (existing rule).
    next_steps = (report.get('recommended_next_steps') or []) if vis.get('next_steps', False) else []
    if next_steps:
        sec_num = str(len(sections_html) + 1)
        sections_html.append(f"<section class='sec'><h2>{sec_num}. Recommended Next Steps</h2>{li_list(next_steps)}</section>")

    # Section 5 — Document Privacy & Retention (ONLY when visitor uploaded documents!)
    if show_doc_privacy and uploaded_docs:
        sec_num = str(len(sections_html) + 1)
        doc_rows = []
        for d in uploaded_docs:
            up_str = (d.uploaded_at or d.created_at).strftime('%Y-%m-%d %H:%M UTC')
            exp_str = d.expires_at.strftime('%Y-%m-%d %H:%M UTC') if d.expires_at else 'Policy Default'
            status_lbl = 'Temporary Storage (Active)' if (d.status == 'active' and not d.is_expired) else d.status.title()
            doc_rows.append(
                "<tr>"
                f"<td>{html.escape(d.original_filename)}</td>"
                f"<td>{html.escape(status_lbl)}</td>"
                f"<td>{html.escape(up_str)}</td>"
                f"<td><strong>{html.escape(exp_str)}</strong></td>"
                "</tr>"
            )
        policy_copy = (
            "Documents uploaded during your consultation are temporarily stored for five days "
            "from their respective upload times and will be automatically deleted after the retention period."
        )
        if retention_notice and retention_notice.strip() != policy_copy:
            policy_copy = f"{policy_copy} ({retention_notice.strip()})"

        sections_html.append(
            f"<section class='sec avoid-break'><h2>{sec_num}. Document Privacy &amp; Retention</h2>"
            f"<p>{html.escape(policy_copy)}</p>"
            "<table class='sol-table'><thead><tr>"
            "<th>Uploaded Document</th><th>Storage Status</th><th>Uploaded (UTC)</th><th>Scheduled Deletion (UTC)</th>"
            "</tr></thead><tbody>" + "".join(doc_rows) + "</tbody></table>"
            "<p class='mini'>Original uploaded documents are never attached to emails by default. "
            "Deleting uploaded documents does not recall already dispatched report emails.</p>"
            "</section>"
        )

    company_meta = (
        f"<div><span class='meta-lbl'>Organization</span><span class='meta-val'>{html.escape(meta.get('company_name') or '')}</span></div>"
        if meta.get('company_name') else ''
    )
    logo_img = f"<img src='{logo_uri}' alt='CALDIM Logo' class='brand-logo' />" if logo_uri else f"<span class='brand-mark'>{brand}</span>"
    event_name = html.escape(meta.get('event_name') or '')
    booth = html.escape(meta.get('booth_number') or '')
    company = html.escape(meta.get('event_company') or 'CALDIM')
    event_meta = (f"<div><span class='meta-lbl'>Event</span><span class='meta-val'>{event_name}</span></div>" if event_name else '') + \
        (f"<div><span class='meta-lbl'>Booth</span><span class='meta-val'>Booth No. {booth}</span></div>" if booth else '')
    event_footer = (f"<br/><strong>{event_name}</strong>" if event_name else '') + \
        (f" &bull; Visit us at Booth {booth}" if booth else '') + (f" &bull; {company}" if (event_name or booth) else '')
    event_invite = (f"<div class='contact-highlight-row'><strong>Visit us at Booth {booth}</strong>"
                    + (f" during {event_name}" if event_name else '') + " to learn more about our solutions.</div>") if booth else ''

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{title}</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 20mm 16mm 22mm 16mm;
    @bottom-left {{
      content: "{brand} · {website_esc} · {support_email_esc}";
      font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #5E6763;
    }}
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #5E6763;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
    color: #191D1B;
    font-size: 10pt;
    line-height: 1.5;
    margin: 0;
    padding: 0;
  }}
  a {{ color: #126D65; text-decoration: underline; word-break: break-all; }}
  .doc-header {{
    border-bottom: 2.5px solid #0B3D2E;
    padding-bottom: 12px;
    margin-bottom: 16px;
  }}
  .header-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 10px;
  }}
  .brand-row {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .brand-logo {{
    height: 30px;
    width: auto;
  }}
  .brand-sub {{
    font-size: 9.5pt;
    font-weight: 700;
    color: #126D65;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}
  h1.doc-title {{
    margin: 4px 0 10px 0;
    font-size: 18pt;
    color: #0B3D2E;
    line-height: 1.2;
  }}
  .meta-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px 16px;
    background: #F4F8F5;
    border: 1px solid #D5E2DA;
    border-radius: 6px;
    padding: 10px 12px;
    font-size: 9pt;
  }}
  .meta-lbl {{
    display: inline-block;
    font-weight: 700;
    color: #4A5550;
    margin-right: 6px;
  }}
  .meta-val {{ color: #191D1B; }}
  .sec {{ margin-top: 14px; margin-bottom: 12px; }}
  h2 {{
    font-size: 12.5pt;
    color: #0B3D2E;
    border-bottom: 1px solid #DDE5E0;
    padding-bottom: 4px;
    margin: 0 0 8px 0;
    page-break-after: avoid;
  }}
  h4 {{
    font-size: 10pt;
    color: #126D65;
    margin: 8px 0 4px 0;
    page-break-after: avoid;
  }}
  p {{ margin: 4px 0 6px 0; }}
  ul {{ margin: 4px 0 8px 18px; padding: 0; }}
  li {{ margin-bottom: 3px; }}
  .card {{
    border: 1px solid #DDE2DE;
    border-left: 3.5px solid #126D65;
    border-radius: 5px;
    background: #FAFBF9;
    padding: 9px 11px;
    margin-bottom: 9px;
  }}
  .prod-card {{
    border-left-color: #0B3D2E;
    background: #F6FAF7;
  }}
  .card-head {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 4px;
    font-size: 10pt;
  }}
  .pid {{
    background: #E8F2F0;
    color: #0B3D2E;
    font-family: Consolas, monospace;
    font-size: 8.5pt;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
  }}
  .badge {{
    font-size: 7.5pt;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
    margin-left: auto;
    text-transform: uppercase;
  }}
  .badge-visitor {{ background: #E9F5EE; color: #0B3D2E; border: 1px solid #B7DEC8; }}
  .badge-ai {{ background: #FEF6E6; color: #8A5300; border: 1px solid #F3D9A6; }}
  .sub, .mini {{ font-size: 9pt; color: #39423E; }}
  .sol-table {{
    width: 100%;
    border-collapse: collapse;
    margin: 6px 0 10px 0;
    font-size: 9pt;
  }}
  .sol-table thead {{ display: table-header-group; }}
  .sol-table th {{
    background: #0B3D2E;
    color: #FFFFFF;
    text-align: left;
    padding: 7px 8px;
    font-size: 8.5pt;
    font-weight: 700;
  }}
  .sol-table td {{
    border: 1px solid #D5DDD8;
    padding: 7px 8px;
    vertical-align: top;
  }}
  .sol-table tr:nth-child(even) td {{ background: #F8FAF8; }}
  .col-id {{ width: 14%; font-family: Consolas, monospace; font-weight: 700; color: #0B3D2E; }}
  .col-sol {{ width: 54%; }}
  .col-ben {{ width: 32%; }}
  .link-row {{ font-size: 9pt; margin-top: 4px; }}
  .portal-note {{ font-size: 9pt; color: #4A5550; margin-top: 6px; }}
  .disclaimer-box {{
    background: #F7F7F4;
    border: 1px solid #DDE2DE;
    border-radius: 5px;
    padding: 8px 10px;
    font-size: 8.5pt;
    color: #4A5550;
    margin-top: 8px;
  }}
  .contact-highlight-box {{
    margin-top: 16px;
    background: #ECF7F2;
    border: 1.5px solid #126D65;
    border-left: 5px solid #0B3D2E;
    border-radius: 7px;
    padding: 12px 14px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .contact-highlight-title {{
    font-size: 9.5pt;
    font-weight: 700;
    color: #0B3D2E;
    margin: 0 0 6px 0;
    text-transform: uppercase;
    letter-spacing: 0.4px;
  }}
  .contact-highlight-row {{
    font-size: 9.5pt;
    color: #191D1B;
    margin: 4px 0;
  }}
  .highlight-pill {{
    display: inline-block;
    background: #0B3D2E;
    color: #FFFFFF !important;
    padding: 3px 10px;
    border-radius: 4px;
    font-weight: 700;
    text-decoration: none;
    margin-left: 4px;
  }}
  .highlight-email {{
    display: inline-block;
    background: #FFFFFF;
    color: #0B3D2E !important;
    border: 1px solid #126D65;
    padding: 2px 9px;
    border-radius: 4px;
    font-weight: 700;
    text-decoration: none;
    margin-left: 4px;
  }}
  .footer-disclaimer {{
    margin-top: 12px;
    padding-top: 8px;
    border-top: 1px solid #D5DDD8;
    font-size: 8pt;
    color: #5E6763;
    line-height: 1.4;
  }}
  .avoid-break {{ break-inside: avoid; page-break-inside: avoid; }}
</style>
</head>
<body>
  <header class="doc-header">
    <div class="header-top">
      <div class="brand-row">
        {logo_img}
        <span class="brand-sub">{brand}</span>
      </div>
      <div style="font-size:8.5pt;color:#4A5550;">Ref: <strong>{html.escape(meta.get('consultation_reference', ''))}</strong></div>
    </div>
    <h1 class="doc-title">{title}</h1>
    <div class="meta-grid">
      <div><span class="meta-lbl">Visitor</span><span class="meta-val">{html.escape(meta.get('visitor_name', 'Visitor'))}</span></div>
      {company_meta}
      <div><span class="meta-lbl">Consultation Date</span><span class="meta-val">{html.escape(meta.get('session_date', ''))}</span></div>
      <div><span class="meta-lbl">Duration</span><span class="meta-val">{html.escape(meta.get('duration', 'N/A'))}</span></div>
      {event_meta}
    </div>
  </header>

  {"".join(sections_html)}

  <div class="contact-highlight-box">
    <div class="contact-highlight-title">Connect With CALDIM Engineering</div>
    <div class="contact-highlight-row">
      <strong>Official Website:</strong>
      <a href="{website_esc}" class="highlight-pill">{website_esc}</a>
    </div>
    <div class="contact-highlight-row">
      <strong>If you have any queries, please contact us:</strong>
      <a href="mailto:{support_email_esc}" class="highlight-email">{support_email_esc}</a>
    </div>
    {event_invite}
  </div>

  <footer class="footer-disclaimer">
    <strong>{brand}</strong> &bull; <a href="{website_esc}"><strong>{website_esc}</strong></a> &bull; <a href="mailto:{support_email_esc}"><strong>{support_email_esc}</strong></a><br/>
    {footer_note}{event_footer}
  </footer>
</body>
</html>"""


def _render_a4_pdf_via_browser(html_content: str) -> Optional[bytes]:
    binary = _find_chromium_binary()
    if not binary:
        return None
    tmp_dir = tempfile.mkdtemp(prefix='caldim_pdf_')
    try:
        html_path = os.path.join(tmp_dir, 'report.html')
        pdf_path = os.path.join(tmp_dir, 'report.pdf')
        with open(html_path, 'w', encoding='utf-8') as fh:
            fh.write(html_content)

        file_url = Path(html_path).resolve().as_uri()
        cmd = [
            binary,
            '--headless',
            '--disable-gpu',
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--no-pdf-header-footer',
            f'--print-to-pdf={pdf_path}',
            file_url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and os.path.isfile(pdf_path) and os.path.getsize(pdf_path) > 500:
            with open(pdf_path, 'rb') as pf:
                data = pf.read()
            if data.startswith(b'%PDF'):
                return data
    except Exception as exc:
        logger.warning(f"Chromium headless PDF rendering failed, using ReportLab fallback: {exc}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return None


def _render_a4_pdf_via_reportlab(
    report: Dict[str, Any],
    meta: Dict[str, Any],
    uploaded_docs: List[Any],
    config: Any,
    retention_notice: str,
) -> bytes:
    """Fallback A4 ReportLab PDF builder with Unicode font registration, clickable links & page numbers."""
    font_name = _register_reportlab_unicode_font()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('RepTitle', parent=styles['Heading1'], fontName=font_name, fontSize=17, textColor=colors.HexColor('#0B3D2E'), spaceAfter=6)
    meta_style = ParagraphStyle('RepMeta', parent=styles['Normal'], fontName=font_name, fontSize=9, textColor=colors.HexColor('#3F4A45'), leading=13, spaceAfter=8)
    h2_style = ParagraphStyle('RepH2', parent=styles['Heading2'], fontName=font_name, fontSize=12, textColor=colors.HexColor('#0B3D2E'), spaceBefore=10, spaceAfter=5)
    body_style = ParagraphStyle('RepBody', parent=styles['Normal'], fontName=font_name, fontSize=9.5, textColor=colors.HexColor('#191D1B'), leading=13.5, spaceAfter=5)
    small_style = ParagraphStyle('RepSmall', parent=styles['Normal'], fontName=font_name, fontSize=8.5, textColor=colors.HexColor('#4A5550'), leading=12, spaceAfter=4)

    brand = getattr(config, 'company_branding', 'CAL SmartAssist') or 'CAL SmartAssist'
    rep_title = getattr(config, 'report_title', 'Business Consultation Report') or 'Business Consultation Report'
    website = getattr(config, 'company_website', 'https://caldimproducts.com/') or 'https://caldimproducts.com/'
    footer_note = getattr(config, 'pdf_footer_text', '') or 'Confidential — Advisory AI consultation report.'

    story: List[Any] = []
    logo_path = _find_caldim_logo_path()
    if logo_path:
        try:
            story.append(RLImage(logo_path, width=32 * mm, height=11 * mm, kind='proportional'))
            story.append(Spacer(1, 3))
        except Exception:
            pass

    story.append(Paragraph(html.escape(f"{brand} — {rep_title}"), title_style))
    comp_line = f" | Organization: <b>{html.escape(meta['company_name'])}</b>" if meta.get('company_name') else ''
    story.append(Paragraph(
        f"Visitor: <b>{html.escape(meta.get('visitor_name', 'Visitor'))}</b>{comp_line}<br/>"
        f"Date: {html.escape(meta.get('session_date', ''))} | Reference: <b>{html.escape(meta.get('consultation_reference', ''))}</b> | Duration: {html.escape(meta.get('duration', 'N/A'))}"
        + (f"<br/>Event: <b>{html.escape(meta['event_name'])}</b>" if meta.get('event_name') else '')
        + (f" | Booth No. <b>{html.escape(meta['booth_number'])}</b>" if meta.get('booth_number') else ''),
        meta_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0B3D2E'), spaceAfter=8))

    vis = getattr(config, 'section_visibility', None) or {}
    summary = report.get('consultation_summary') or {}
    problems = report.get('problem_statements') or []
    solutions = report.get('suggested_solutions') or []
    products = report.get('recommended_products') or []
    next_steps = report.get('recommended_next_steps') or []

    if vis.get('summary', True):
        story.append(Paragraph("1. Summary of the Chat", h2_style))
        if summary.get('purpose'):
            story.append(Paragraph(f"<b>Purpose:</b> {html.escape(summary['purpose'])}", body_style))
        if summary.get('executive_overview'):
            story.append(Paragraph(html.escape(summary['executive_overview']), body_style))
        for req in summary.get('business_requirements') or []:
            story.append(Paragraph(f"&bull; {html.escape(req)}", body_style))
        for dp in summary.get('key_discussion_points') or []:
            story.append(Paragraph(f"&bull; {html.escape(dp)}", small_style))

    if vis.get('problem_statements', True) and problems:
        story.append(Paragraph("2. Identified Problem Statements", h2_style))
        for p in problems:
            tag = 'Visitor-Stated' if p.get('source_type') == 'visitor_stated' else 'AI-Observed'
            story.append(Paragraph(
                f"<b>[{html.escape(p.get('problem_id', 'PROB'))}] {html.escape(p.get('title', ''))}</b> (<i>{tag}</i>)<br/>"
                f"{html.escape(p.get('description', ''))}",
                body_style,
            ))

    if vis.get('suggested_solutions', True) and solutions:
        sec_n = '3' if (vis.get('problem_statements', True) and problems) else '2'
        story.append(Paragraph(f"{sec_n}. Suggested Solutions", h2_style))
        rows = [['Ref', 'Recommended Solution & Approach', 'Expected Benefits']]
        for sol in solutions:
            bens = "; ".join(sol.get('expected_benefits') or []) or 'Process standardization'
            rows.append([
                Paragraph(html.escape(sol.get('problem_id', 'ADVISORY')), small_style),
                Paragraph(f"<b>{html.escape(sol.get('recommended_solution', ''))}</b><br/>{html.escape(sol.get('approach_explanation', ''))}", small_style),
                Paragraph(html.escape(bens), small_style),
            ])
        tbl = Table(rows, colWidths=[24 * mm, 96 * mm, 52 * mm], repeatRows=1)
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0B3D2E')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#D0DAD4')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(tbl)

    solution = report.get('solution_consultation') or {}
    if solution.get('requirements'):
        story.append(Paragraph("Requirements & Proposed Solution", h2_style))
        for label, values in (('Your requirements', solution.get('requirements')),
                              ('Optional areas to consider', solution.get('optional_areas')),
                              ('Integrations requested', solution.get('integrations')),
                              ('Common challenges', solution.get('problems')),
                              ('Proposed modules', solution.get('modules')),
                              ('Proposed workflow (not a documented product workflow)', solution.get('proposed_workflow'))):
            if values:
                story.append(Paragraph(f"<b>{html.escape(label)}:</b>", body_style))
                for value in values:
                    story.append(Paragraph(f"&bull; {html.escape(str(value))}", small_style))
        if solution.get('proposed_solution'):
            story.append(Paragraph(html.escape(solution['proposed_solution']), body_style))

    if vis.get('available_products', True):
        story.append(Paragraph("CALDIM's Available Products", h2_style))
        if products:
            for rp in products:
                purl = rp.get('website_url') or website
                fit_lines = ''
                if rp.get('suitability'):
                    fit_lines += f"Suitability: {html.escape(rp['suitability'])}<br/>"
                if rp.get('requirements_addressed'):
                    fit_lines += f"Relates to: {html.escape(', '.join(rp['requirements_addressed']))}<br/>"
                if rp.get('missing'):
                    fit_lines += f"To confirm: {html.escape('; '.join(rp['missing'][:4]))}<br/>"
                story.append(Paragraph(
                    f"<b>{html.escape(rp.get('product_name', ''))}</b> — {html.escape(rp.get('verified_description', ''))}<br/>"
                    + fit_lines +
                    f"Capabilities: {html.escape(', '.join(rp.get('relevant_features') or []))}<br/>"
                    f"Website: <link href=\"{html.escape(purl)}\"><u><font color=\"#126D65\">{html.escape(purl)}</font></u></link>",
                    body_style,
                ))
        else:
            story.append(Paragraph("No directly matching CALDIM product was identified for the discussed requirements.", body_style))
        story.append(Paragraph(
            f"Official website: <link href=\"{html.escape(website)}\"><u><font color=\"#126D65\">{html.escape(website)}</font></u></link>",
            small_style,
        ))

    for item in report.get('products_explored') or []:
        story.append(Paragraph(f"Product Explored: {html.escape(item.get('product_name', ''))}", h2_style))
        for label, key in (('Questions asked', 'questions'), ('Your requirements', 'visitor_requirements'),
                           ('Documented information', 'documented_information'), ('Limitations', 'limitations')):
            values = item.get(key) or []
            if values:
                story.append(Paragraph(f"<b>{label}:</b>", body_style))
                for value in values:
                    story.append(Paragraph(f"&bull; {html.escape(value)}", small_style))
        if item.get('suitability'):
            story.append(Paragraph(f"<b>Suitability:</b> {html.escape(item['suitability'])}", small_style))

    if next_steps and vis.get('next_steps', False):
        story.append(Paragraph("Recommended Next Steps", h2_style))
        for step in next_steps:
            story.append(Paragraph(f"&bull; {html.escape(step)}", body_style))

    if vis.get('document_privacy', True) and uploaded_docs:
        story.append(Paragraph("Document Privacy & Retention", h2_style))
        story.append(Paragraph(
            "Documents uploaded during your consultation are temporarily stored for five days from their respective upload times and will be automatically deleted after the retention period.",
            small_style,
        ))
        for d in uploaded_docs:
            exp_s = d.expires_at.strftime('%Y-%m-%d %H:%M UTC') if d.expires_at else 'Policy Default'
            story.append(Paragraph(f"&bull; {html.escape(d.original_filename)} — Temporary Storage (Expires {exp_s})", small_style))

    support_email = (getattr(config, 'support_contact', '') or 'support@caldimengg.in').strip() or 'support@caldimengg.in'
    contact_tbl = Table(
        [[Paragraph(
            f"<b>Connect With CALDIM Engineering</b><br/>"
            f"<b>Official Website:</b> <link href=\"{html.escape(website)}\"><u><font color=\"#0B3D2E\"><b>{html.escape(website)}</b></font></u></link><br/>"
            f"<b>If you have any queries, please contact us:</b> <link href=\"mailto:{html.escape(support_email)}\"><u><font color=\"#0B3D2E\"><b>{html.escape(support_email)}</b></font></u></link>",
            body_style,
        )]],
        colWidths=[172 * mm],
    )
    contact_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#ECF7F2')),
        ('BOX', (0, 0), (-1, -1), 1.2, colors.HexColor('#126D65')),
        ('LINEBEFORE', (0, 0), (0, -1), 4, colors.HexColor('#0B3D2E')),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(Spacer(1, 8))
    story.append(contact_tbl)
    story.append(Spacer(1, 6))
    story.append(Paragraph(html.escape(footer_note), small_style))

    def _draw_footer(canvas_obj, doc_obj):
        canvas_obj.saveState()
        canvas_obj.setFont(font_name, 8)
        canvas_obj.setFillColor(colors.HexColor('#5E6763'))
        canvas_obj.drawString(16 * mm, 12 * mm, f"{brand} | {website} | {support_email}")
        event_line = ' | '.join(x for x in (meta.get('event_name') or '',
                                            f"Visit us at Booth {meta['booth_number']}" if meta.get('booth_number') else '') if x)
        if event_line:
            canvas_obj.drawString(16 * mm, 8 * mm, event_line)
        canvas_obj.drawRightString(A4[0] - 16 * mm, 12 * mm, f"Page {canvas_obj.getPageNumber()}")
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buffer.getvalue()


def render_consultation_report_pdf_bytes(
    report: Dict[str, Any],
    meta: Dict[str, Any],
    uploaded_docs: List[Any],
    config: Any,
    retention_notice: str,
) -> bytes:
    """Renders A4 branded Business Consultation Report PDF with HarfBuzz shaping when available."""
    html_content = build_consultation_report_html(report, meta, uploaded_docs, config, retention_notice)
    shaped_pdf = _render_a4_pdf_via_browser(html_content)
    if shaped_pdf:
        return shaped_pdf
    return _render_a4_pdf_via_reportlab(report, meta, uploaded_docs, config, retention_notice)
