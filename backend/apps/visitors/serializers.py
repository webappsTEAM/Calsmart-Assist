from rest_framework import serializers
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent

class VisitorSerializer(serializers.ModelSerializer):
    mobile = serializers.CharField(source='primary_mobile', read_only=True)
    email = serializers.CharField(source='primary_email', read_only=True)

    class Meta:
        model = Visitor
        fields = [
            'id',
            'full_name',
            'company_name',
            'industry',
            'designation',
            'company_size',
            'operational_scale',
            'preferred_contact_method',
            'visitor_mode',
            'visitor_category',
            'business_intent',
            'email_verification_status',
            'is_anonymized',
            'mobile',
            'email',
            'created_at',
        ]

class VisitorRegistrationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255)
    company_name = serializers.CharField(max_length=255)
    industry = serializers.CharField(max_length=150)
    designation = serializers.CharField(max_length=150)
    mobile = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    email = serializers.EmailField()
    consent_storage = serializers.BooleanField(default=True)
    consent_email = serializers.BooleanField(default=False)
    consent_marketing = serializers.BooleanField(default=False)

