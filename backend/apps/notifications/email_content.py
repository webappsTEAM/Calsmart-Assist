"""Branded consultation summary email (v2): template and escaped content blocks.

Blocks are computed from the already validated structured report (the same
grounded data as the PDF) and the authoritative event configuration. Every
dynamic value is HTML-escaped here; the template only places them.
"""
import html
from typing import Any, Dict, List

REPORT_SUBJECT_V2 = 'Your CALDIM Consultation Summary{{event_subject_suffix}}'

_P = 'margin:0 0 12px 0;'
_H = 'margin:18px 0 8px 0;font-size:15px;color:#0B3D2E;'
_UL = 'margin:0 0 12px 0;padding-left:20px;'

REPORT_BODY_HTML_V2 = (
    '<div style="background:#F4F6F5;padding:12px 0;">'
    '<div style="font-family:Arial,Helvetica,sans-serif;max-width:600px;margin:0 auto;background:#FFFFFF;'
    'color:#191D1B;border:1px solid #DDE2DE;border-radius:10px;overflow:hidden;">'
    '<div style="background:#0B3D2E;color:#FFFFFF;padding:18px 20px;">'
    '{{logo_html}}'
    '<p style="margin:8px 0 0 0;font-size:16px;font-weight:bold;line-height:1.3;">{{event_name}}</p>'
    '{{booth_header_html}}'
    '</div>'
    '<div style="padding:20px;font-size:14px;line-height:1.6;">'
    '{{greeting_html}}'
    '{{thanks_html}}'
    '{{summary_html}}'
    '{{problem_html}}'
    '{{solutions_html}}'
    '{{products_explored_html}}'
    '{{limitations_html}}'
    '{{next_steps_html}}'
    '<p style="' + _P + '">Your detailed consultation report is attached as a PDF.</p>'
    '{{document_retention_html}}'
    '{{invitation_html}}'
    '<p style="' + _P + '">If you have any queries, please contact us: '
    '<a href="mailto:{{support_email}}" style="color:#126D65;">{{support_email}}</a></p>'
    '<p style="margin:16px 0 0 0;">Best regards,<br/><strong>{{event_company}} Team</strong></p>'
    '</div>'
    '<div style="background:#ECF7F2;border-top:1px solid #DDE2DE;padding:14px 20px;font-size:12px;'
    'line-height:1.6;color:#3F4A45;text-align:center;">'
    '{{footer_html}}'
    '</div></div></div>'
)

REPORT_BODY_TEXT_V2 = (
    '{{greeting_text}}'
    '{{thanks_text}}\n\n'
    '{{summary_text}}'
    'Your detailed consultation report is attached as a PDF.\n\n'
    '{{document_retention_block}}'
    '{{invitation_text}}'
    'If you have any queries, please contact us: {{support_email}}\n\n'
    'Best regards,\n{{event_company}} Team\n\n'
    '{{footer_text}}'
)

REPORT_VARIABLES_V2 = [
    'event_name', 'event_subject_suffix', 'booth_number', 'event_company', 'company_website', 'support_email',
    'logo_html', 'booth_header_html', 'greeting_html', 'greeting_text', 'thanks_html', 'thanks_text',
    'summary_html', 'summary_text', 'problem_html', 'solutions_html', 'products_explored_html',
    'limitations_html', 'next_steps_html', 'invitation_html', 'invitation_text', 'footer_html', 'footer_text',
    'document_retention_html', 'document_retention_block', 'consultation_reference', 'visitor_name',
]


def _e(value) -> str:
    return html.escape(str(value or ''))


def _ul(items: List[str]) -> str:
    items = [i for i in (items or []) if str(i or '').strip()]
    if not items:
        return ''
    return f'<ul style="{_UL}">' + ''.join(f'<li>{_e(i)}</li>' for i in items) + '</ul>'


def _section(title: str, body: str) -> str:
    return f'<h3 style="{_H}">{_e(title)}</h3>{body}' if body else ''


def authorized_name(visitor) -> str:
    """A name the visitor provided themselves; anonymous/default names are not used."""
    name = (getattr(visitor, 'full_name', '') or '').strip()
    if (not name or name == 'Expo Visitor' or getattr(visitor, 'is_anonymized', False)
            or getattr(visitor, 'visitor_mode', 'registered') == 'anonymous'):
        return ''
    return name


def build_email_blocks(report: Dict[str, Any], visitor, branding, website: str, logo_url: str = '',
                       show_next_steps: bool = True) -> Dict[str, str]:
    report = report or {}
    event, booth, company = branding.event_name, branding.booth_number, branding.company_name
    name = authorized_name(visitor)
    summary = report.get('consultation_summary') or {}
    overview = (summary.get('executive_overview') or '').strip()
    problems = report.get('problem_statements') or []
    solutions = report.get('suggested_solutions') or []
    products = report.get('recommended_products') or []
    explored = report.get('products_explored') or []
    limitations = report.get('limitations') or []
    next_steps = (report.get('recommended_next_steps') or []) if show_next_steps else []

    blocks = {
        'logo_html': (f'<img src="{_e(logo_url)}" alt="{_e(company)}" width="120" '
                      'style="display:block;height:auto;max-width:120px;" />'
                      if logo_url else f'<p style="margin:0;font-size:20px;font-weight:bold;">{_e(company)}</p>'),
        'booth_header_html': (f'<p style="margin:4px 0 0 0;font-size:13px;color:#CBE8D8;">Booth No. {_e(booth)}</p>'
                              if booth else ''),
        'greeting_html': f'<p style="{_P}">Dear <strong>{_e(name)}</strong>,</p>' if name else f'<p style="{_P}">Hello,</p>',
        'greeting_text': f'Dear {name},\n\n' if name else 'Hello,\n\n',
        'thanks_html': f'<p style="{_P}">Thank you for visiting {_e(company)}'
                       + (f' at the {_e(event)}' if event else '') + '. Here is a summary of your consultation.</p>',
        'thanks_text': f'Thank you for visiting {company}' + (f' at the {event}' if event else '')
                       + '. Here is a summary of your consultation.',
    }
    blocks['summary_html'] = _section('Consultation Summary', f'<p style="{_P}">{_e(overview)}</p>' if overview else '')
    blocks['problem_html'] = _section('Problem Statement', _ul([p.get('title') or p.get('description') for p in problems[:4]]))
    solution = report.get('solution_consultation') or {}
    solution_items = [s.get('recommended_solution') for s in solutions[:4]]
    if solution.get('proposed_solution'):
        solution_items = [solution['proposed_solution']] + solution_items[:3]

    def _product_line(p):
        line = p.get('product_name') or ''
        if p.get('suitability'):
            line += f" — {p['suitability']}"
        if p.get('missing'):
            line += ' (to confirm: ' + '; '.join(p['missing'][:3]) + ')'
        return line
    product_items = [_product_line(p) for p in products[:4]]
    solutions_body = ''
    if solution.get('requirements'):
        solutions_body += f'<p style="{_P}"><strong>Your requirements:</strong></p>' + _ul(solution['requirements'])
    solutions_body += _ul(solution_items)
    if solution.get('modules'):
        solutions_body += f'<p style="{_P}"><strong>Proposed modules:</strong></p>' + _ul(solution['modules'][:8])
    if product_items:
        solutions_body += f'<p style="{_P}"><strong>Documented CALDIM products:</strong></p>' + _ul(product_items)
        if any(p.get('suitability') and p['suitability'] != 'Confirmed fit' for p in products[:4]):
            solutions_body += (f'<p style="{_P}font-size:13px;color:#4A5550;">Candidate products are not yet confirmed '
                               'by reviewed product evidence; the CALDIM team will confirm suitability.</p>')
    blocks['solutions_html'] = _section('Suggested Solutions', solutions_body)

    explored_parts = []
    for item in explored:
        part = [f'<h3 style="{_H}">Product Explored: {_e(item.get("product_name"))}</h3>']
        for label, key in (('Questions asked', 'questions'), ('Your requirements', 'visitor_requirements'),
                           ('Documented information', 'documented_information'), ('Limitations', 'limitations')):
            if item.get(key):
                part.append(f'<p style="margin:0 0 4px 0;"><strong>{label}:</strong></p>' + _ul(item[key]))
        if item.get('suitability'):
            part.append(f'<p style="{_P}"><strong>Suitability:</strong> {_e(item["suitability"])}</p>')
        explored_parts.append(''.join(part))
    if explored and report.get('includes_general_consultation'):
        explored_parts.append(f'<p style="{_P}font-size:13px;color:#4A5550;">Your general consultation is summarised above; '
                              'each product chat is listed separately.</p>')
    blocks['products_explored_html'] = ''.join(explored_parts)
    blocks['limitations_html'] = _section('Limitations', _ul(limitations[:4]))
    blocks['next_steps_html'] = _section('Next Steps', _ul(next_steps[:5]))

    site = _e(website)
    invite = (f'Visit us at Booth {_e(booth)}' + (f' during the {_e(event)}' if event else '')
              + ' to learn more about our solutions. ') if booth else ''
    blocks['invitation_html'] = (
        '<div style="background:#ECF7F2;border-left:4px solid #0B3D2E;border-radius:6px;padding:12px 14px;margin:16px 0;">'
        f'<p style="margin:0;">{invite}Explore our products: '
        f'<a href="{site}" style="color:#0B3D2E;font-weight:bold;">{site}</a></p></div>')
    blocks['invitation_text'] = (f'Visit us at Booth {booth}' + (f' during the {event}' if event else '')
                                 + ' to learn more about our solutions.\n' if booth else '') + f'Explore our products: {website}\n\n'
    footer_lines = [x for x in (event, f'Visit us at Booth {booth}' if booth else '', company) if x]
    blocks['footer_html'] = '<br/>'.join(f'<strong>{_e(x)}</strong>' if i == 0 else _e(x) for i, x in enumerate(footer_lines)) + \
        f'<br/><a href="{site}" style="color:#126D65;">{site}</a>'
    blocks['footer_text'] = '\n'.join(footer_lines + [website]) + '\n'

    text = []
    if overview:
        text.append('Consultation summary:\n' + overview)
    if problems:
        text.append('Problem statement:\n' + '\n'.join(f'- {p.get("title") or p.get("description")}' for p in problems[:4]))
    if solution.get('requirements'):
        text.append('Your requirements:\n' + '\n'.join(f'- {r}' for r in solution['requirements']))
    if solution_items:
        text.append('Suggested solutions:\n' + '\n'.join(f'- {s}' for s in solution_items if s))
    if solution.get('modules'):
        text.append('Proposed modules:\n' + '\n'.join(f'- {m}' for m in solution['modules'][:8]))
    if product_items:
        text.append('Documented CALDIM products:\n' + '\n'.join(f'- {p}' for p in product_items if p))
    for item in explored:
        lines = [f'Product explored: {item.get("product_name")}']
        for label, key in (('Questions asked', 'questions'), ('Documented information', 'documented_information'),
                           ('Limitations', 'limitations')):
            lines += [f'{label}:'] + [f'- {v}' for v in item.get(key) or []] if item.get(key) else []
        if item.get('suitability'):
            lines.append(item['suitability'])
        text.append('\n'.join(lines))
    if next_steps:
        text.append('Next steps:\n' + '\n'.join(f'- {s}' for s in next_steps[:5]))
    blocks['summary_text'] = ''.join(t + '\n\n' for t in text)
    return blocks
