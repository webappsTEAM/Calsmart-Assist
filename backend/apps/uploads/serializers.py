from rest_framework import serializers
from apps.uploads.models import MobileUploadSession, UploadedDocument


class UploadedDocumentSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()
    file_size_formatted = serializers.SerializerMethodField()
    is_image = serializers.BooleanField(read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    remaining_seconds = serializers.IntegerField(read_only=True)

    class Meta:
        model = UploadedDocument
        fields = [
            'id',
            'original_filename',
            'file_type',
            'file_extension',
            'file_size',
            'file_size_formatted',
            'is_image',
            'validation_status',
            'processing_status',
            'text_summary',
            'extracted_text',
            'error_message',
            'storage_type',
            'uploaded_at',
            'expires_at',
            'status',
            'is_expired',
            'remaining_seconds',
            'deleted_at',
            'retention_policy_version',
            'created_at',
            'processed_at',
            'download_url',
        ]

    def get_download_url(self, obj):
        return f"/api/v1/uploads/documents/{obj.id}/download/"

    def get_file_size_formatted(self, obj):
        size = obj.file_size
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.1f} KB"
        else:
            return f"{size / (1024 * 1024):.1f} MB"


class MobileUploadSessionSerializer(serializers.ModelSerializer):
    documents = UploadedDocumentSerializer(many=True, read_only=True)
    visitor_name = serializers.CharField(source='visitor.full_name', read_only=True)
    company_name = serializers.CharField(source='visitor.company_name', read_only=True)
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = MobileUploadSession
        fields = [
            'id',
            'status',
            'expires_at',
            'is_active',
            'visitor_name',
            'company_name',
            'documents',
            'created_at',
        ]
