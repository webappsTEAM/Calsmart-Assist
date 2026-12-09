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
from reportlab.pdfgen import canvas as rl_canvas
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
    """Builds semantic, escaped A4 HTML for corporate HarfBuzz PDF rendering & previews."""
    vis = getattr(config, 'section_visibility', None) or {}
    show_summary = vis.get('summary', True)
    show_problems = vis.get('problem_statements', True)
    show_solutions = vis.get('suggested_solutions', True)
    show_products = vis.get('available_products', True)
    show_doc_privacy = vis.get('document_privacy', True)

    logo_uri = _get_logo_data_uri(getattr(config, 'logo_url', ''))
    brand = html.escape(getattr(config, 'company_branding', 'CAL SmartAssist') or 'CAL SmartAssist')
    report_type_lbl = html.escape(getattr(config, 'report_title', 'Business Consultation Report') or 'Business Consultation Report')
    subject_title = html.escape(report.get('report_subject_title') or report_type_lbl)
    website = (getattr(config, 'company_website', 'https://caldimproducts.com/') or 'https://caldimproducts.com/').strip()
    if not website.startswith(('http://', 'https://')):
        website = 'https://caldimproducts.com/'
    website_esc = html.escape(website)
    support_email = (getattr(config, 'support_contact', '') or 'support@caldimengg.in').strip() or 'support@caldimengg.in'
    support_email_esc = html.escape(support_email)
    footer_note = html.escape(
        getattr(config, 'pdf_footer_text', '')
        or 'Confidential — Prepared exclusively for the consultation participant. AI-assisted insights are advisory and should be reviewed with CALDIM engineering prior to implementation.'
    )

    summary = report.get('consultation_summary') or {}
    problems = report.get('problem_statements') or []
    solutions = report.get('suggested_solutions') or []
    products = report.get('recommended_products') or []
    doc_findings = report.get('document_findings') or summary.get('document_findings') or []
    solution = report.get('solution_consultation') or {}
    modules_structured = report.get('proposed_modules_structured') or []
    practical_example = report.get('practical_example') or None

    def li_list(items: List[str]) -> str:
        valid = [html.escape(str(x)) for x in (items or []) if str(x or '').strip()]
        if not valid:
            return ''
        return '<ul>' + ''.join(f'<li>{v}</li>' for v in valid) + '</ul>'

    sections_html: List[str] = []

    def next_sec_num() -> str:
        return str(len(sections_html) + 1)

    # 1. Executive Summary
    if show_summary:
        exec_parts = []
        if summary.get('executive_overview'):
            exec_parts.append(f"<p class='lead-para'>{html.escape(summary['executive_overview'])}</p>")
        if summary.get('purpose') and summary['purpose'].lower() not in (summary.get('executive_overview') or '').lower():
            exec_parts.append(f"<p class='purpose-pill'><strong>Focus Area:</strong> {html.escape(summary['purpose'])}</p>")
        if uploaded_docs and doc_findings:
            exec_parts.append(f"<h4>Reviewed Document Highlights</h4>{li_list(doc_findings)}")
        if exec_parts:
            sections_html.append(
                f"<section class='sec'><h2>{next_sec_num()}. Executive Summary</h2>"
                + "".join(exec_parts) + "</section>"
            )

    # 2. Business Requirements (Essential vs Optional)
    essential_reqs = list(solution.get('requirements') or summary.get('business_requirements') or report.get('business_requirements') or [])
    optional_reqs = list(solution.get('optional_areas') or [])
    integrations = list(solution.get('integrations') or [])
    extra_points = [pt for pt in (summary.get('key_discussion_points') or []) if pt not in essential_reqs]
    if show_summary and (essential_reqs or optional_reqs or integrations or extra_points):
        req_parts = []
        if essential_reqs:
            req_parts.append(f"<h4>Essential Requirements</h4>{li_list(essential_reqs)}")
        if optional_reqs:
            req_parts.append(f"<h4>Optional &amp; Secondary Considerations</h4>{li_list(optional_reqs)}")
        if integrations:
            req_parts.append(f"<h4>Requested Integrations</h4>{li_list(integrations)}")
        if extra_points:
            req_parts.append(f"<h4>Additional Context</h4>{li_list(extra_points)}")
        sections_html.append(
            f"<section class='sec'><h2>{next_sec_num()}. Business Requirements</h2>"
            + "".join(req_parts) + "</section>"
        )

    # 3. Identified Challenges
    sol_common_problems = list(solution.get('problems') or [])
    if show_problems and (problems or sol_common_problems):
        prob_cards = []
        for p in problems:
            is_visitor = p.get('source_type') == 'visitor_stated'
            src_label = 'Customer-Stated' if is_visitor else 'AI-Inferred Observation'
            badge_cls = 'badge-visitor' if is_visitor else 'badge-ai'
            inner = [
                f"<div class='card-head'><strong>{html.escape(p.get('title', 'Operational Challenge'))}</strong>"
                f"<span class='badge {badge_cls}'>{src_label}</span></div>",
                f"<p>{html.escape(p.get('description', ''))}</p>",
            ]
            if p.get('business_impact'):
                inner.append(f"<p class='sub'><strong>Operational Impact:</strong> {html.escape(p['business_impact'])}</p>")
            if p.get('constraints'):
                inner.append(f"<div class='sub'><strong>Constraints:</strong>{li_list(p['constraints'])}</div>")
            prob_cards.append("<div class='card avoid-break'>" + "".join(inner) + "</div>")
        extra_challenges_html = ''
        if sol_common_problems and not problems:
            extra_challenges_html = li_list(sol_common_problems)
        elif sol_common_problems:
            extra_challenges_html = f"<h4>Additional Process Challenges</h4>{li_list(sol_common_problems)}"
        sections_html.append(
            f"<section class='sec'><h2>{next_sec_num()}. Identified Challenges</h2>"
            + "".join(prob_cards) + extra_challenges_html + "</section>"
        )

    # 4. Suggested Solution (Product-independent)
    if show_solutions and (solution.get('proposed_solution') or solutions):
        sol_parts = []
        if solution.get('proposed_solution'):
            sol_parts.append(f"<p class='lead-para'>{html.escape(solution['proposed_solution'])}</p>")
        if solutions:
            for sol in solutions:
                sol_title = html.escape(sol.get('recommended_solution', ''))
                approach = html.escape(sol.get('approach_explanation', ''))
                impl = html.escape(sol.get('implementation_approach') or '')
                sol_parts.append(
                    "<div class='card avoid-break'>"
                    f"<div class='card-head'><strong>{sol_title}</strong></div>"
                    f"<p>{approach}</p>"
                    + (f"<p class='sub'><strong>Implementation Approach:</strong> {impl}</p>" if impl else '')
                    + "</div>"
                )
        sections_html.append(
            f"<section class='sec'><h2>{next_sec_num()}. Suggested Solution</h2>"
            + "".join(sol_parts) + "</section>"
        )

    # 5. Proposed Modules Table
    if show_solutions and modules_structured:
        mod_rows = []
        for m in modules_structured:
            mod_rows.append(
                "<tr class='avoid-break'>"
                f"<td class='col-mod'><strong>{html.escape(m.get('module', ''))}</strong></td>"
                f"<td class='col-purp'>{html.escape(m.get('purpose', ''))}</td>"
                f"<td class='col-func'>{html.escape(m.get('functionality', ''))}</td>"
                "</tr>"
            )
        sections_html.append(
            f"<section class='sec'><h2>{next_sec_num()}. Proposed Modules</h2>"
            "<table class='corp-table'><thead><tr>"
            "<th>Module</th><th>Purpose</th><th>Relevant Functionality</th>"
            "</tr></thead><tbody>" + "".join(mod_rows) + "</tbody></table></section>"
        )

    # 6. Proposed Workflow (Process Flow Diagram)
    workflow_steps = list(solution.get('proposed_workflow') or [])
    if show_solutions and workflow_steps:
        step_nodes = []
        for idx, st in enumerate(workflow_steps[:8]):
            step_nodes.append(
                "<div class='wf-step'>"
                f"<div class='wf-num'>Step {idx + 1}</div>"
                f"<div class='wf-txt'>{html.escape(str(st))}</div>"
                "</div>"
            )
            if idx < len(workflow_steps[:8]) - 1:
                step_nodes.append("<div class='wf-arrow'>&rarr;</div>")
        sections_html.append(
            f"<section class='sec avoid-break'><h2>{next_sec_num()}. Proposed Workflow</h2>"
            "<p class='mini'>Illustrative target operational workflow (proposed independently of specific product manuals):</p>"
            "<div class='wf-flow'>" + "".join(step_nodes) + "</div></section>"
        )

    # 7. Practical Example
    if show_solutions and practical_example and practical_example.get('steps'):
        ex_steps = li_list(practical_example['steps'])
        sections_html.append(
            f"<section class='sec avoid-break'><h2>{next_sec_num()}. Practical Example</h2>"
            "<div class='example-box'>"
            f"<div class='example-lbl'>{html.escape(practical_example.get('label', 'Illustrative Scenario'))}</div>"
            f"<p class='sub'>{html.escape(practical_example.get('context', ''))}</p>"
            f"{ex_steps}"
            "</div></section>"
        )

    # 8. Expected Operational Benefits
    all_benefits = []
    seen_b = set()
    for sol in solutions:
        for b in (sol.get('expected_benefits') or []):
            b_clean = str(b or '').strip()
            if b_clean and b_clean.lower() not in seen_b:
                seen_b.add(b_clean.lower())
                all_benefits.append(b_clean)
    if show_solutions and all_benefits:
        sections_html.append(
            f"<section class='sec avoid-break'><h2>{next_sec_num()}. Expected Benefits</h2>"
            + li_list(all_benefits[:6]) + "</section>"
        )

    # 9. Recommended CALDIM Products & Custom Software Development
    custom_prop = report.get('custom_development_proposal') or solution.get('custom_development_proposal')
    if show_products:
        if products:
            sec_num = next_sec_num()
            prod_blocks = []
            for rp in products:
                pname = html.escape(rp.get('product_name', 'Platform'))
                pcat = html.escape(rp.get('product_category') or '')
                pdesc = html.escape(rp.get('verified_description', ''))
                purl = rp.get('website_url') or website
                if not str(purl).startswith(('http://', 'https://')):
                    purl = website
                purl_esc = html.escape(purl)
                pfeats = li_list(rp.get('relevant_features') or [])
                phelps = html.escape(rp.get('how_it_helps') or '')

                block = [
                    f"<div class='card prod-card avoid-break'><div class='card-head'><strong>{pname}</strong>"
                    + (f"<span class='cat-pill'>{pcat}</span>" if pcat else '')
                    + (f"<span class='badge badge-visitor'>{html.escape(rp['suitability'])}</span>" if rp.get('suitability') else '')
                    + "</div>",
                    f"<p>{pdesc}</p>",
                ]
                if pfeats:
                    block.append(f"<div class='sub'><strong>Documented Functional Areas:</strong>{pfeats}</div>")
                if phelps:
                    block.append(f"<p class='sub'><strong>Relevance to Your Requirements:</strong> {phelps}</p>")
                if rp.get('missing'):
                    block.append("<div class='sub'><strong>Items to Confirm with Engineering:</strong>" + li_list(rp['missing'][:4]) + "</div>")
                block.append(f"<p class='link-row'>Official Product Page: <a href='{purl_esc}'>{purl_esc}</a></p></div>")
                prod_blocks.append("".join(block))

            comp_html = ''
            if len(products) >= 2:
                comp_rows = []
                for rp in products:
                    reqs_str = ', '.join(rp.get('requirements_addressed') or []) or rp.get('product_category') or 'General Operations'
                    conf_str = '; '.join((rp.get('missing') or [])[:2]) or 'Confirm technical scope and integrations'
                    comp_rows.append(
                        "<tr class='avoid-break'>"
                        f"<td>{html.escape(reqs_str)}</td>"
                        f"<td><strong>{html.escape(rp.get('product_name', ''))}</strong></td>"
                        f"<td>{html.escape(conf_str)}</td>"
                        "</tr>"
                    )
                comp_html = (
                    "<h4>Product Fit Comparison</h4>"
                    "<table class='corp-table'><thead><tr>"
                    "<th>Customer Requirement</th><th>Relevant Product</th><th>Additional Confirmation</th>"
                    "</tr></thead><tbody>" + "".join(comp_rows) + "</tbody></table>"
                )

            sections_html.append(
                f"<section class='sec'><h2>{sec_num}. Recommended CALDIM Products</h2>"
                + "".join(prod_blocks) + comp_html
                + f"<p class='portal-note'>Explore all platforms at <a href='{website_esc}'>{website_esc}</a>.</p>"
                "</section>"
            )
        elif not custom_prop:
            sec_num = next_sec_num()
            sections_html.append(
                f"<section class='sec avoid-break'><h2>{sec_num}. Recommended CALDIM Products</h2>"
                "<div class='card'><p><strong>Our CALDIM engineering team can custom-build and deliver a tailored solution designed specifically for these requirements.</strong></p>"
                f"<p class='portal-note'>Learn more about CALDIM engineering capabilities at <a href='{website_esc}'>{website_esc}</a>.</p>"
                "</div></section>"
            )

    if show_products and isinstance(custom_prop, dict) and custom_prop.get('overview'):
        sec_num = next_sec_num()
        ctitle = html.escape(custom_prop.get('title') or 'Proposed Custom Software Development')
        coverview = html.escape(custom_prop.get('overview') or '')
        cparts = [f"<div class='card prod-card avoid-break'><div class='card-head'><strong>{ctitle}</strong><span class='cat-pill'>Custom Engineering</span></div><p>{coverview}</p>"]
        if custom_prop.get('automation_opportunities'):
            cparts.append(f"<div class='sub'><strong>Automation Opportunities:</strong>{li_list(custom_prop['automation_opportunities'])}</div>")
        if custom_prop.get('potential_integrations'):
            cparts.append(f"<div class='sub'><strong>Potential Integrations:</strong>{li_list(custom_prop['potential_integrations'])}</div>")
        if custom_prop.get('feasibility_considerations'):
            cparts.append(f"<div class='sub'><strong>Development &amp; Feasibility Considerations:</strong>{li_list(custom_prop['feasibility_considerations'])}</div>")
        if custom_prop.get('feasibility_note'):
            cparts.append(f"<p class='mini'><strong>Note:</strong> {html.escape(custom_prop['feasibility_note'])}</p>")
        cparts.append("</div>")
        sections_html.append(f"<section class='sec'><h2>{sec_num}. {ctitle}</h2>" + "".join(cparts) + "</section>")

    # Products explored in product-specific chats (deterministic, grouped per product)
    explored = report.get('products_explored') or []
    if explored:
        sec_num = next_sec_num()
        blocks = []
        for item in explored:
            head = html.escape(item.get('product_name', ''))
            cat = html.escape(item.get('category', ''))
            parts = [f"<div class='card prod-card avoid-break'><div class='card-head'><strong>Product Explored: {head}</strong>"
                     + (f"<span class='cat-pill'>{cat}</span>" if cat else '') + "</div>"]
            if item.get('questions'):
                parts.append(f"<div class='sub'><strong>Questions Asked:</strong>{li_list(item['questions'])}</div>")
            if item.get('visitor_requirements'):
                parts.append(f"<div class='sub'><strong>Your Requirements:</strong>{li_list(item['visitor_requirements'])}</div>")
            if item.get('documented_information'):
                parts.append(f"<div class='sub'><strong>Documented Information:</strong>{li_list(item['documented_information'])}</div>")
            if item.get('limitations'):
                parts.append(f"<div class='sub'><strong>Items to Confirm:</strong>{li_list(item['limitations'])}</div>")
            if item.get('suitability'):
                parts.append(f"<p class='mini'><strong>Fit Assessment:</strong> {html.escape(item['suitability'])}</p>")
            blocks.append(''.join(parts) + '</div>')
        sections_html.append(f"<section class='sec'><h2>{sec_num}. Products Explored</h2>" + ''.join(blocks) + "</section>")

    # Next steps follow the admin section visibility switch
    next_steps = (report.get('recommended_next_steps') or []) if vis.get('next_steps', False) else []
    if next_steps:
        sections_html.append(f"<section class='sec avoid-break'><h2>{next_sec_num()}. Suggested Next Steps</h2>{li_list(next_steps)}</section>")

    # Document Privacy & Retention (ONLY when visitor uploaded documents)
    if show_doc_privacy and uploaded_docs:
        sec_num = next_sec_num()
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
            "<table class='corp-table'><thead><tr>"
            "<th>Uploaded Document</th><th>Storage Status</th><th>Uploaded (UTC)</th><th>Scheduled Deletion (UTC)</th>"
            "</tr></thead><tbody>" + "".join(doc_rows) + "</tbody></table>"
            "<p class='mini'>Original uploaded documents are never attached to emails by default. "
            "Deleting uploaded documents does not recall already dispatched report emails.</p>"
            "</section>"
        )

    logo_img = f"<img src='{logo_uri}' alt='CALDIM Logo' class='brand-logo' />" if logo_uri else f"<span class='brand-mark'>{brand}</span>"
    event_name = html.escape(meta.get('event_name') or '')
    booth = html.escape(meta.get('booth_number') or '')
    ref_esc = html.escape(meta.get('consultation_reference', ''))

    info_rows = [
        ("Prepared For", html.escape(meta.get('visitor_name', 'Visitor'))),
        ("Organization", html.escape(meta.get('company_name') or '')),
        ("Consultation Date", html.escape(meta.get('session_date', ''))),
        ("Report Reference", ref_esc),
        ("Consultation Duration", html.escape(meta.get('duration', ''))),
        ("Event & Booth", f"{event_name} · Booth No. {booth}" if (event_name and booth) else (event_name or (f"Booth No. {booth}" if booth else ''))),
    ]
    info_grid_items = [
        f"<div class='info-cell'><span class='meta-lbl'>{lbl}</span><span class='meta-val'>{val}</span></div>"
        for lbl, val in info_rows if val
    ]

    booth_footer = f" · Booth No. {booth}" if booth else ''
    event_invite = (
        f"<div class='contact-highlight-row'><strong>{event_name}</strong>"
        + (f" &bull; <strong>Visit us at Booth {booth}</strong>" if booth else '')
        + "</div>"
    ) if (event_name or booth) else ''

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{subject_title}</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 19mm 16mm 19mm 16mm;
    @top-left {{
      content: "{brand} · {report_type_lbl}";
      font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #5E6763;
      border-bottom: 0.5pt solid #DDE5E0;
      padding-bottom: 4pt;
    }}
    @top-right {{
      content: "Ref: {ref_esc}";
      font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #5E6763;
      border-bottom: 0.5pt solid #DDE5E0;
      padding-bottom: 4pt;
    }}
    @bottom-left {{
      content: "{brand} · {website_esc} · {support_email_esc}{booth_footer}";
      font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #5E6763;
      border-top: 0.5pt solid #DDE5E0;
      padding-top: 4pt;
    }}
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #5E6763;
      border-top: 0.5pt solid #DDE5E0;
      padding-top: 4pt;
    }}
  }}
  @page :first {{
    margin-top: 16mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Nirmala UI", "Noto Sans Tamil", "Segoe UI", Arial, sans-serif;
    color: #1A201D;
    background: #FFFFFF;
    font-size: 10.5pt;
    line-height: 1.55;
    margin: 0;
    padding: 0;
  }}
  a {{ color: #126D65; text-decoration: underline; word-break: break-word; }}
  .doc-header {{
    border-bottom: 2.5px solid #0B3D2E;
    padding-bottom: 10px;
    margin-bottom: 14px;
  }}
  .header-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
  }}
  .brand-row {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .brand-logo {{ height: 32px; width: auto; }}
  .brand-mark {{ font-weight: 800; font-size: 13pt; color: #0B3D2E; }}
  .brand-divider {{ color: #C5D1CA; font-weight: 300; }}
  .brand-sub {{
    font-size: 9pt;
    font-weight: 700;
    color: #126D65;
    letter-spacing: 0.05em;
    text-transform: uppercase;
  }}
  .event-pill {{
    font-size: 8.5pt;
    font-weight: 600;
    color: #0B3D2E;
    background: #F1F6F3;
    border: 1px solid #D0DDD6;
    padding: 3px 9px;
    border-radius: 4px;
  }}
  .report-kicker {{
    font-size: 9pt;
    font-weight: 700;
    color: #126D65;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin: 4px 0 2px 0;
  }}
  h1.doc-title {{
    margin: 0 0 14px 0;
    font-size: 26pt;
    font-weight: 700;
    color: #0B3D2E;
    line-height: 1.15;
    letter-spacing: -0.01em;
  }}
  .meta-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px 20px;
    background: #F7F9F8;
    border: 1px solid #DCE5E0;
    border-radius: 6px;
    padding: 12px 14px;
    font-size: 9.5pt;
  }}
  .info-cell {{ display: flex; flex-direction: column; gap: 1px; }}
  .meta-lbl {{
    font-size: 7.5pt;
    font-weight: 700;
    color: #5A6660;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .meta-val {{ color: #111815; font-weight: 600; }}
  .sec {{ margin-top: 13px; margin-bottom: 10px; }}
  h2 {{
    font-size: 15pt;
    font-weight: 700;
    color: #0B3D2E;
    border-bottom: 1.5px solid #DCE5E0;
    padding-bottom: 5px;
    margin: 0 0 10px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}
  h4 {{
    font-size: 11.5pt;
    font-weight: 700;
    color: #126D65;
    margin: 10px 0 5px 0;
    break-after: avoid;
    page-break-after: avoid;
  }}
  p {{ margin: 5px 0 7px 0; }}
  .lead-para {{ font-size: 10.5pt; color: #1A201D; }}
  .purpose-pill {{
    display: inline-block;
    background: #F1F6F3;
    border-left: 3px solid #126D65;
    padding: 5px 10px;
    font-size: 9.5pt;
    border-radius: 0 4px 4px 0;
  }}
  ul {{ margin: 4px 0 8px 18px; padding: 0; }}
  li {{ margin-bottom: 4px; }}
  .card {{
    border: 1px solid #DCE5E0;
    border-left: 3.5px solid #126D65;
    border-radius: 5px;
    background: #FAFBF9;
    padding: 10px 13px;
    margin-bottom: 10px;
  }}
  .prod-card {{
    border-left-color: #0B3D2E;
    background: #F7FAF8;
  }}
  .card-head {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 6px;
    font-size: 11pt;
    color: #0B3D2E;
  }}
  .cat-pill {{
    background: #E8F2F0;
    color: #0B3D2E;
    font-size: 8pt;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 4px;
  }}
  .badge {{
    font-size: 7.5pt;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 4px;
    margin-left: auto;
    text-transform: uppercase;
  }}
  .badge-visitor {{ background: #E9F5EE; color: #0B3D2E; border: 1px solid #B7DEC8; }}
  .badge-ai {{ background: #FEF6E6; color: #8A5300; border: 1px solid #F3D9A6; }}
  .sub, .mini {{ font-size: 9.5pt; color: #343E3A; }}
  .corp-table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 9.5pt;
  }}
  .corp-table thead {{ display: table-header-group; }}
  .corp-table th {{
    background: #0B3D2E;
    color: #FFFFFF;
    text-align: left;
    padding: 8px 10px;
    font-size: 9pt;
    font-weight: 700;
  }}
  .corp-table td {{
    border-bottom: 1px solid #DCE5E0;
    padding: 8px 10px;
    vertical-align: top;
  }}
  .corp-table tr:nth-child(even) td {{ background: #F8FAF9; }}
  .col-mod {{ width: 24%; color: #0B3D2E; }}
  .col-purp {{ width: 38%; }}
  .col-func {{ width: 38%; }}
  .wf-flow {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    margin: 8px 0;
    padding: 10px;
    background: #F7F9F8;
    border: 1px solid #DCE5E0;
    border-radius: 6px;
  }}
  .wf-step {{
    flex: 1 1 130px;
    background: #FFFFFF;
    border: 1px solid #C8D6CE;
    border-top: 3px solid #0B3D2E;
    border-radius: 4px;
    padding: 7px 9px;
  }}
  .wf-num {{ font-size: 7.5pt; font-weight: 700; color: #126D65; text-transform: uppercase; }}
  .wf-txt {{ font-size: 9pt; color: #1A201D; margin-top: 2px; line-height: 1.35; }}
  .wf-arrow {{ font-size: 13pt; font-weight: 700; color: #126D65; }}
  .example-box {{
    background: #F7F9F8;
    border: 1px solid #DCE5E0;
    border-left: 4px solid #0B3D2E;
    border-radius: 5px;
    padding: 10px 13px;
  }}
  .example-lbl {{
    font-size: 8.5pt;
    font-weight: 700;
    color: #126D65;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 4px;
  }}
  .link-row {{ font-size: 9.5pt; margin-top: 6px; }}
  .portal-note {{ font-size: 9.5pt; color: #4A5550; margin-top: 8px; }}
  .contact-highlight-box {{
    margin-top: 10px;
    background: #F4F8F6;
    border: 1px solid #C5D8CE;
    border-left: 4px solid #0B3D2E;
    border-radius: 6px;
    padding: 9px 12px;
  }}
  .contact-highlight-title {{
    font-size: 10pt;
    font-weight: 700;
    color: #0B3D2E;
    margin: 0 0 6px 0;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .contact-highlight-row {{ font-size: 9.5pt; color: #1A201D; margin: 4px 0; }}
  .highlight-pill {{
    display: inline-block;
    background: #0B3D2E;
    color: #FFFFFF !important;
    padding: 2px 9px;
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
    margin-top: 8px;
    padding-top: 6px;
    border-top: 1px solid #DCE5E0;
    font-size: 8pt;
    color: #5E6763;
    line-height: 1.35;
  }}
  .avoid-break {{ break-inside: avoid; page-break-inside: avoid; }}
</style>
</head>
<body>
  <header class="doc-header">
    <div class="header-top">
      <div class="brand-row">
        {logo_img}
        <span class="brand-divider">|</span>
        <span class="brand-sub">{brand}</span>
      </div>
      {f"<span class='event-pill'>{event_name}</span>" if event_name else ''}
    </div>
    <div class="report-kicker">{report_type_lbl}</div>
    <h1 class="doc-title">{subject_title}</h1>
    <div class="meta-grid">
      {"".join(info_grid_items)}
    </div>
  </header>

  {"".join(sections_html)}

  <div class="avoid-break">
    <div class="contact-highlight-box">
      <div class="contact-highlight-title">Connect With CALDIM Engineering</div>
      {event_invite}
      <div class="contact-highlight-row">
        <strong>Official Website:</strong>
        <a href="{website_esc}" class="highlight-pill">{website_esc}</a>
      </div>
      <div class="contact-highlight-row">
        <strong>If you have any queries, please contact us:</strong>
        <a href="mailto:{support_email_esc}" class="highlight-email">{support_email_esc}</a>
      </div>
    </div>

    <footer class="footer-disclaimer">
      {footer_note}
    </footer>
  </div>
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


class _NumberedCanvas(rl_canvas.Canvas):
    """Two-pass ReportLab canvas supporting accurate 'Page X of Y' footers."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_chrome(num_pages)
            super().showPage()
        super().save()

    def _draw_page_chrome(self, total_pages: int):
        chrome = getattr(self, '_caldim_chrome', {}) or {}
        font_name = chrome.get('font_name', 'Helvetica')
        brand = chrome.get('brand', 'CAL SmartAssist')
        website = chrome.get('website', 'https://caldimproducts.com/')
        support_email = chrome.get('support_email', 'support@caldimengg.in')
        booth = chrome.get('booth', '')
        ref = chrome.get('ref', '')
        report_type_lbl = chrome.get('report_type_lbl', 'Business Consultation Report')
        page_num = self.getPageNumber()

        self.saveState()
        self.setFont(font_name, 8)
        self.setFillColor(colors.HexColor('#5E6763'))
        if page_num > 1:
            self.drawString(16 * mm, A4[1] - 12 * mm, f"{brand} · {report_type_lbl}")
            if ref:
                self.drawRightString(A4[0] - 16 * mm, A4[1] - 12 * mm, f"Ref: {ref}")
            self.setStrokeColor(colors.HexColor('#DDE5E0'))
            self.setLineWidth(0.5)
            self.line(16 * mm, A4[1] - 14 * mm, A4[0] - 16 * mm, A4[1] - 14 * mm)

        self.setStrokeColor(colors.HexColor('#DDE5E0'))
        self.setLineWidth(0.5)
        self.line(16 * mm, 16 * mm, A4[0] - 16 * mm, 16 * mm)
        booth_str = f" · Booth No. {booth}" if booth else ''
        self.drawString(16 * mm, 11 * mm, f"{brand} · {website} · {support_email}{booth_str}")
        self.drawRightString(A4[0] - 16 * mm, 11 * mm, f"Page {page_num} of {total_pages}")
        self.restoreState()


def _render_a4_pdf_via_reportlab(
    report: Dict[str, Any],
    meta: Dict[str, Any],
    uploaded_docs: List[Any],
    config: Any,
    retention_notice: str,
) -> bytes:
    """Fallback A4 ReportLab PDF builder with Unicode font registration, clickable links & Page X of Y."""
    font_name = _register_reportlab_unicode_font()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=20 * mm,
        bottomMargin=22 * mm,
    )
    styles = getSampleStyleSheet()
    kicker_style = ParagraphStyle('RepKicker', parent=styles['Normal'], fontName=font_name, fontSize=8.5, textColor=colors.HexColor('#126D65'), spaceAfter=2)
    title_style = ParagraphStyle('RepTitle', parent=styles['Heading1'], fontName=font_name, fontSize=24, leading=28, textColor=colors.HexColor('#0B3D2E'), spaceAfter=8)
    h2_style = ParagraphStyle('RepH2', parent=styles['Heading2'], fontName=font_name, fontSize=14, leading=18, textColor=colors.HexColor('#0B3D2E'), spaceBefore=12, spaceAfter=5, keepWithNext=True)
    h4_style = ParagraphStyle('RepH4', parent=styles['Heading3'], fontName=font_name, fontSize=11, leading=14, textColor=colors.HexColor('#126D65'), spaceBefore=7, spaceAfter=3, keepWithNext=True)
    body_style = ParagraphStyle('RepBody', parent=styles['Normal'], fontName=font_name, fontSize=10, textColor=colors.HexColor('#1A201D'), leading=14.5, spaceAfter=5)
    small_style = ParagraphStyle('RepSmall', parent=styles['Normal'], fontName=font_name, fontSize=9, textColor=colors.HexColor('#4A5550'), leading=13, spaceAfter=4)

    brand = getattr(config, 'company_branding', 'CAL SmartAssist') or 'CAL SmartAssist'
    report_type_lbl = getattr(config, 'report_title', 'Business Consultation Report') or 'Business Consultation Report'
    subject_title = report.get('report_subject_title') or report_type_lbl
    website = getattr(config, 'company_website', 'https://caldimproducts.com/') or 'https://caldimproducts.com/'
    support_email = (getattr(config, 'support_contact', '') or 'support@caldimengg.in').strip() or 'support@caldimengg.in'
    footer_note = getattr(config, 'pdf_footer_text', '') or 'Confidential — Prepared exclusively for the consultation participant. AI-assisted insights are advisory and should be reviewed with CALDIM engineering prior to implementation.'

    story: List[Any] = []
    logo_path = _find_caldim_logo_path()
    if logo_path:
        try:
            story.append(RLImage(logo_path, width=32 * mm, height=11 * mm, kind='proportional'))
            story.append(Spacer(1, 4))
        except Exception:
            pass

    story.append(Paragraph(html.escape(f"{brand} | {report_type_lbl}".upper()), kicker_style))
    story.append(Paragraph(html.escape(subject_title), title_style))

    event_name = meta.get('event_name') or ''
    booth = meta.get('booth_number') or ''
    event_booth = f"{event_name} · Booth No. {booth}" if (event_name and booth) else (event_name or (f"Booth No. {booth}" if booth else ''))
    info_pairs = [
        ("Prepared For", meta.get('visitor_name', 'Visitor')),
        ("Organization", meta.get('company_name') or ''),
        ("Consultation Date", meta.get('session_date', '')),
        ("Report Reference", meta.get('consultation_reference', '')),
        ("Duration", meta.get('duration', '')),
        ("Event & Booth", event_booth),
    ]
    non_empty_pairs = [(k, v) for k, v in info_pairs if v]
    grid_rows = []
    for i in range(0, len(non_empty_pairs), 2):
        left = non_empty_pairs[i]
        right = non_empty_pairs[i + 1] if i + 1 < len(non_empty_pairs) else ('', '')
        grid_rows.append([
            Paragraph(f"<font size='8' color='#5A6660'><b>{html.escape(left[0]).upper()}</b></font><br/><b>{html.escape(str(left[1]))}</b>", small_style),
            Paragraph(f"<font size='8' color='#5A6660'><b>{html.escape(right[0]).upper()}</b></font><br/><b>{html.escape(str(right[1]))}</b>", small_style) if right[0] else '',
        ])
    if grid_rows:
        info_tbl = Table(grid_rows, colWidths=[86 * mm, 86 * mm])
        info_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F7F9F8')),
            ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#DCE5E0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(info_tbl)
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0B3D2E'), spaceAfter=8))

    vis = getattr(config, 'section_visibility', None) or {}
    summary = report.get('consultation_summary') or {}
    problems = report.get('problem_statements') or []
    solutions = report.get('suggested_solutions') or []
    products = report.get('recommended_products') or []
    next_steps = report.get('recommended_next_steps') or []
    solution = report.get('solution_consultation') or {}
    modules_structured = report.get('proposed_modules_structured') or []
    practical_example = report.get('practical_example') or None

    sec_idx = 0

    def add_sec_heading(text: str):
        nonlocal sec_idx
        sec_idx += 1
        story.append(Paragraph(f"{sec_idx}. {text}", h2_style))

    if vis.get('summary', True) and (summary.get('executive_overview') or summary.get('purpose')):
        add_sec_heading("Executive Summary")
        if summary.get('executive_overview'):
            story.append(Paragraph(html.escape(summary['executive_overview']), body_style))
        if summary.get('purpose'):
            story.append(Paragraph(f"<b>Focus Area:</b> {html.escape(summary['purpose'])}", small_style))

    essential_reqs = list(solution.get('requirements') or summary.get('business_requirements') or report.get('business_requirements') or [])
    optional_reqs = list(solution.get('optional_areas') or [])
    if vis.get('summary', True) and (essential_reqs or optional_reqs):
        add_sec_heading("Business Requirements")
        if essential_reqs:
            story.append(Paragraph("Essential Requirements", h4_style))
            for req in essential_reqs:
                story.append(Paragraph(f"&bull; {html.escape(str(req))}", body_style))
        if optional_reqs:
            story.append(Paragraph("Optional & Secondary Considerations", h4_style))
            for opt in optional_reqs:
                story.append(Paragraph(f"&bull; {html.escape(str(opt))}", small_style))

    if vis.get('problem_statements', True) and problems:
        add_sec_heading("Identified Challenges")
        for p in problems:
            tag = 'Customer-Stated' if p.get('source_type') == 'visitor_stated' else 'AI-Inferred Observation'
            story.append(Paragraph(
                f"<b>{html.escape(p.get('title', ''))}</b> (<i>{tag}</i>)<br/>"
                f"{html.escape(p.get('description', ''))}",
                body_style,
            ))

    if vis.get('suggested_solutions', True) and (solution.get('proposed_solution') or solutions):
        add_sec_heading("Suggested Solution")
        if solution.get('proposed_solution'):
            story.append(Paragraph(html.escape(solution['proposed_solution']), body_style))
        for sol in solutions:
            story.append(Paragraph(f"<b>{html.escape(sol.get('recommended_solution', ''))}</b><br/>{html.escape(sol.get('approach_explanation', ''))}", body_style))

    if vis.get('suggested_solutions', True) and modules_structured:
        add_sec_heading("Proposed Modules")
        mod_rows = [['Module', 'Purpose', 'Relevant Functionality']]
        for m in modules_structured:
            mod_rows.append([
                Paragraph(f"<b>{html.escape(m.get('module', ''))}</b>", small_style),
                Paragraph(html.escape(m.get('purpose', '')), small_style),
                Paragraph(html.escape(m.get('functionality', '')), small_style),
            ])
        mtbl = Table(mod_rows, colWidths=[42 * mm, 65 * mm, 65 * mm], repeatRows=1)
        mtbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0B3D2E')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('LINEBELOW', (0, 1), (-1, -1), 0.5, colors.HexColor('#DCE5E0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(mtbl)

    if vis.get('suggested_solutions', True) and (solution.get('proposed_workflow') or []):
        add_sec_heading("Proposed Workflow")
        for idx, step in enumerate(solution['proposed_workflow'][:8]):
            story.append(Paragraph(f"<b>Step {idx + 1}:</b> {html.escape(str(step))}", small_style))

    if vis.get('suggested_solutions', True) and practical_example and practical_example.get('steps'):
        add_sec_heading("Practical Example")
        story.append(Paragraph(f"<i>{html.escape(practical_example.get('context', ''))}</i>", small_style))
        for step in practical_example['steps']:
            story.append(Paragraph(f"&bull; {html.escape(str(step))}", small_style))

    custom_prop = report.get('custom_development_proposal') or solution.get('custom_development_proposal')
    if vis.get('available_products', True):
        if products:
            add_sec_heading("Recommended CALDIM Products")
            for rp in products:
                purl = rp.get('website_url') or website
                cat_lbl = f" [{html.escape(rp['product_category'])}]" if rp.get('product_category') else ''
                desc = html.escape(rp.get('verified_description', ''))
                features = [str(f).strip() for f in (rp.get('relevant_features') or []) if str(f).strip()]
                cap_line = f"<br/><b>Documented Functional Areas:</b> {html.escape(', '.join(features))}" if features else ''
                helps_line = f"<br/><b>Relevance:</b> {html.escape(rp['how_it_helps'])}" if rp.get('how_it_helps') else ''
                miss_line = f"<br/><b>Items to Confirm:</b> {html.escape('; '.join(rp['missing'][:3]))}" if rp.get('missing') else ''
                story.append(Paragraph(
                    f"<b>{html.escape(rp.get('product_name', ''))}</b>{cat_lbl}<br/>{desc}"
                    + cap_line + helps_line + miss_line
                    + f"<br/><b>Official Page:</b> <link href=\"{html.escape(purl)}\"><u><font color=\"#126D65\">{html.escape(purl)}</font></u></link>",
                    body_style,
                ))
        elif not custom_prop:
            add_sec_heading("Recommended CALDIM Products")
            story.append(Paragraph("Our CALDIM engineering team can custom-build and deliver a tailored solution designed specifically for these requirements.", body_style))

    if vis.get('available_products', True) and isinstance(custom_prop, dict) and custom_prop.get('overview'):
        add_sec_heading(custom_prop.get('title') or "Custom Software Development")
        story.append(Paragraph(html.escape(custom_prop['overview']), body_style))
        for item in (custom_prop.get('feasibility_considerations') or [])[:4]:
            story.append(Paragraph(f"&bull; {html.escape(str(item))}", small_style))
        if custom_prop.get('feasibility_note'):
            story.append(Paragraph(f"<i>{html.escape(custom_prop['feasibility_note'])}</i>", small_style))

    for item in report.get('products_explored') or []:
        add_sec_heading(f"Product Explored: {item.get('product_name', '')}")
        for label, key in (('Questions Asked', 'questions'), ('Your Requirements', 'visitor_requirements'),
                           ('Documented Information', 'documented_information'), ('Items to Confirm', 'limitations')):
            values = item.get(key) or []
            if values:
                story.append(Paragraph(f"<b>{label}:</b>", body_style))
                for value in values:
                    story.append(Paragraph(f"&bull; {html.escape(value)}", small_style))

    if next_steps and vis.get('next_steps', False):
        add_sec_heading("Suggested Next Steps")
        for step in next_steps:
            story.append(Paragraph(f"&bull; {html.escape(step)}", body_style))

    if vis.get('document_privacy', True) and uploaded_docs:
        add_sec_heading("Document Privacy & Retention")
        story.append(Paragraph(
            "Documents uploaded during your consultation are temporarily stored for five days from their respective upload times and will be automatically deleted after the retention period.",
            small_style,
        ))
        for d in uploaded_docs:
            exp_s = d.expires_at.strftime('%Y-%m-%d %H:%M UTC') if d.expires_at else 'Policy Default'
            story.append(Paragraph(f"&bull; {html.escape(d.original_filename)} — Temporary Storage (Expires {exp_s})", small_style))

    contact_tbl = Table(
        [[Paragraph(
            f"<b>Connect With CALDIM Engineering</b><br/>"
            + (f"<b>{html.escape(event_name)}</b>" + (f" &bull; Booth No. <b>{html.escape(booth)}</b>" if booth else '') + "<br/>" if (event_name or booth) else '')
            + f"<b>Official Website:</b> <link href=\"{html.escape(website)}\"><u><font color=\"#0B3D2E\"><b>{html.escape(website)}</b></font></u></link><br/>"
            + f"<b>If you have any queries, please contact us:</b> <link href=\"mailto:{html.escape(support_email)}\"><u><font color=\"#0B3D2E\"><b>{html.escape(support_email)}</b></font></u></link>",
            body_style,
        )]],
        colWidths=[172 * mm],
    )
    contact_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F4F8F6')),
        ('BOX', (0, 0), (-1, -1), 1.0, colors.HexColor('#C5D8CE')),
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

    def _canvas_maker(*args, **kwargs):
        c = _NumberedCanvas(*args, **kwargs)
        c._caldim_chrome = {
            'font_name': font_name,
            'brand': brand,
            'website': website,
            'support_email': support_email,
            'booth': booth,
            'ref': meta.get('consultation_reference', ''),
            'report_type_lbl': report_type_lbl,
        }
        return c

    doc.build(story, canvasmaker=_canvas_maker)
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
