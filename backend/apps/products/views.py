from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.products.models import Product
from apps.products.serializers import ProductSerializer

class ProductListView(APIView):
    def get(self, request):
        industry = request.query_params.get('industry')
        queryset = Product.objects.filter(status='approved').prefetch_related('capabilities', 'media')
        if industry:
            queryset = [p for p in queryset if any(industry.lower() in ind.lower() for ind in p.industries)]
        serializer = ProductSerializer(queryset, many=True)
        return Response(serializer.data)

class ProductDetailView(APIView):
    def get(self, request, slug):
        prod = Product.objects.filter(slug=slug, status='approved').prefetch_related('capabilities', 'media').first()
        if not prod:
            return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProductSerializer(prod).data)

