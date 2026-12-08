"""Authoritative expo event branding for emails, reports and closing messages.

Values come from the active ExpoEvent row; nothing here is product knowledge.
"""
from dataclasses import dataclass

DEFAULT_COMPANY = 'CALDIM'
DEFAULT_WEBSITE = 'https://caldimproducts.com/'


@dataclass(frozen=True)
class EventBranding:
    event_name: str
    booth_number: str
    company_name: str
    website_url: str

    @property
    def booth_label(self) -> str:
        return f'Booth No. {self.booth_number}' if self.booth_number else ''

    @property
    def visit_line(self) -> str:
        return f'Visit us at Booth {self.booth_number}' if self.booth_number else ''

    def closing_message(self) -> str:
        """Spoken/visible farewell on explicit finish. Never claims an email was sent."""
        where = f' at the {self.event_name}' if self.event_name else ''
        text = f'Thank you for exploring {self.company_name}{where}.'
        if self.booth_number:
            text += f' Visit us at Booth {self.booth_number} to learn more about our solutions.'
        return text

    def as_dict(self) -> dict:
        return {
            'event_name': self.event_name, 'booth_number': self.booth_number,
            'company_name': self.company_name, 'website_url': self.website_url,
            'closing_message': self.closing_message(),
        }


def event_branding(event=None) -> EventBranding:
    if event is None:
        from apps.expo.models import ExpoEvent
        event = ExpoEvent.objects.filter(is_active=True).order_by('created_at').first()
    if event is None:
        return EventBranding('', '', DEFAULT_COMPANY, DEFAULT_WEBSITE)
    return EventBranding(
        event_name=(event.name or '').strip(),
        booth_number=(event.booth_number or '').strip(),
        company_name=(event.company_name or '').strip() or DEFAULT_COMPANY,
        website_url=(event.website_url or '').strip() or DEFAULT_WEBSITE,
    )
