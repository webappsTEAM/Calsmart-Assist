from rest_framework import serializers
from apps.products.models import Product, ProductCapability, ProductMedia

class ProductCapabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCapability
        fields = ['id', 'name', 'description', 'is_verified', 'limitations', 'source_reference']

class ProductMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductMedia
        fields = ['id', 'media_type', 'title', 'url', 'thumbnail_url', 'is_approved']

class ProductSerializer(serializers.ModelSerializer):
    capabilities = ProductCapabilitySerializer(many=True, read_only=True)
    media = ProductMediaSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'slug', 'category', 'tagline', 'description', 
            'status', 'maturity', 'industries', 'supported_problems', 
            'client_references', 'website_url', 'demo_url', 'capabilities', 'media'
        ]

