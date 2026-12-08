import uuid
from django.db import models
from apps.core.models import BaseModel


class ExpoEvent(BaseModel):
    name = models.CharField(max_length=255, default='PSG Technology & Innovation Expo 2026')
    # The slug is an identifier only; existing events keep their original slug.
    slug = models.SlugField(unique=True, default='psg-alumni-expo-2026')
    description = models.TextField(blank=True, default='CALDIM AI Business Consulting & Product Showcase at PSG Technology & Innovation Expo')
    # Authoritative branding for visitor emails, reports and the closing message.
    booth_number = models.CharField(max_length=32, blank=True, default='')
    company_name = models.CharField(max_length=120, blank=True, default='CALDIM')
    website_url = models.URLField(blank=True, default='https://caldimproducts.com/')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    timezone = models.CharField(max_length=64, default='Asia/Kolkata')
    is_active = models.BooleanField(default=True)
    settings = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.name


class ExpoEventDay(BaseModel):
    event = models.ForeignKey(ExpoEvent, on_delete=models.CASCADE, related_name='days')
    day_number = models.PositiveSmallIntegerField(default=1)
    date = models.DateField(null=True, blank=True)
    theme = models.CharField(max_length=255, blank=True, default='Industrial Automation & Smart Operations')
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ['day_number']
        unique_together = ('event', 'day_number')

    def __str__(self):
        return f"{self.event.name} - Day {self.day_number}"


class VisitorAccessConfiguration(BaseModel):
    MODE_CHOICES = (
        ('registered', 'Registered Access (Email OTP)'),
        ('walk_in', 'Open / Walk-in Access'),
    )
    event = models.OneToOneField(ExpoEvent, on_delete=models.CASCADE, related_name='access_config')
    registration_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='walk_in')
    require_otp_verification = models.BooleanField(default=True)
    qr_entry_enabled = models.BooleanField(default=True)
    registered_instructions = models.TextField(
        blank=True,
        default='Verify your email address with a one-time code and complete your visitor details to begin your consultation.',
    )
    walk_in_instructions = models.TextField(
        blank=True,
        default='Open walk-in consultation is active. Enter directly without mandatory registration.',
    )
    updated_by = models.CharField(max_length=150, blank=True, default='Administrator')

    def __str__(self):
        return f"{self.event.name} Access Mode: {self.registration_mode}"


class VisitorRegistrationField(BaseModel):
    FIELD_TYPES = (
        ('text', 'Short Text'),
        ('email', 'Email'),
        ('tel', 'Phone Number'),
        ('select', 'Dropdown Select'),
        ('textarea', 'Long Text'),
    )
    event = models.ForeignKey(ExpoEvent, on_delete=models.CASCADE, related_name='registration_fields')
    field_key = models.CharField(max_length=64)
    label = models.CharField(max_length=120)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPES, default='text')
    placeholder = models.CharField(max_length=200, blank=True, default='')
    options = models.JSONField(default=list, blank=True)
    is_enabled = models.BooleanField(default=True)
    is_required = models.BooleanField(default=False)
    is_system = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'created_at']
        unique_together = ('event', 'field_key')

    def __str__(self):
        return f"{self.event.slug}:{self.field_key} (enabled={self.is_enabled}, required={self.is_required})"


class VisitorRegistration(BaseModel):
    STATUS_CHOICES = (
        ('confirmed', 'Confirmed'),
        ('checked_in', 'Checked In'),
        ('cancelled', 'Cancelled'),
    )
    MODE_CHOICES = (
        ('registered', 'Registered Access (Email OTP)'),
        ('walk_in', 'Open / Walk-in'),
    )
    ENTRY_CHANNEL_CHOICES = (
        ('kiosk', 'Kiosk'),
        ('qr_mobile', 'QR Mobile'),
        ('staff', 'Staff'),
    )
    visitor = models.ForeignKey('visitors.Visitor', on_delete=models.CASCADE, related_name='registrations')
    event = models.ForeignKey(ExpoEvent, on_delete=models.CASCADE, related_name='registrations')
    event_day = models.ForeignKey(ExpoEventDay, on_delete=models.SET_NULL, null=True, blank=True, related_name='registrations')
    session = models.OneToOneField('sessions_app.VisitorSession', on_delete=models.SET_NULL, null=True, blank=True, related_name='registration')
    registration_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='registered')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='confirmed', db_index=True)
    entry_channel = models.CharField(max_length=20, choices=ENTRY_CHANNEL_CHOICES, default='kiosk')
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['event', 'status']),
        ]

    def __str__(self):
        return f"Reg {self.id} ({self.visitor.full_name} - {self.registration_mode} - {self.status})"


class VisitorRegistrationValue(BaseModel):
    registration = models.ForeignKey(VisitorRegistration, on_delete=models.CASCADE, related_name='field_values')
    field = models.ForeignKey(VisitorRegistrationField, on_delete=models.SET_NULL, null=True, blank=True, related_name='values')
    field_key = models.CharField(max_length=64, db_index=True)
    field_label = models.CharField(max_length=120, blank=True, default='')
    value = models.TextField(blank=True, default='')

    class Meta:
        unique_together = ('registration', 'field_key')

    def __str__(self):
        return f"{self.field_key}={self.value[:40]}"


class QrEntrySession(BaseModel):
    STATUS_CHOICES = (
        ('waiting', 'Waiting for Scan'),
        ('scanned', 'Scanned on Mobile'),
        ('completed', 'Completed'),
        ('expired', 'Expired'),
    )
    event = models.ForeignKey(ExpoEvent, on_delete=models.CASCADE, related_name='qr_entry_sessions')
    channel_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='waiting')
    expires_at = models.DateTimeField()
    visitor = models.ForeignKey('visitors.Visitor', on_delete=models.SET_NULL, null=True, blank=True, related_name='qr_entries')
    visitor_session = models.ForeignKey('sessions_app.VisitorSession', on_delete=models.SET_NULL, null=True, blank=True, related_name='qr_entries')
    conversation = models.ForeignKey('conversations.Conversation', on_delete=models.SET_NULL, null=True, blank=True, related_name='qr_entries')
    registration = models.ForeignKey(VisitorRegistration, on_delete=models.SET_NULL, null=True, blank=True, related_name='qr_entries')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"QrEntry {self.channel_token} ({self.status})"


