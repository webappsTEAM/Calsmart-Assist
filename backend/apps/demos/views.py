from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from apps.conversations.models import Conversation
from apps.products.models import Product
from apps.demos.models import DemoRequest
from apps.staff.models import FollowUpTask

class DemoRequestView(APIView):
    def post(self, request):
        conversation_id = request.data.get('conversation_id')
        product_id = request.data.get('product_id')
        preferred_time = request.data.get('preferred_time', 'During Expo')

        conv = get_object_or_404(Conversation, id=conversation_id)
        prod = Product.objects.filter(id=product_id).first() or Product.objects.filter(name__icontains=product_id).first()
        if not prod:
            prod = Product.objects.first()

        demo = DemoRequest.objects.create(
            conversation=conv,
            visitor=conv.visitor,
            product=prod,
            preferred_time=preferred_time
        )

        # Create FollowUpTask for staff
        FollowUpTask.objects.create(
            visitor=conv.visitor,
            task_type='schedule_demo',
            priority='high',
            notes=f"Demo requested for {prod.name} (Preferred: {preferred_time})"
        )

        return Response({
            'success': True,
            'message': f"Product demo for {prod.name} successfully scheduled with our engineering team."
        }, status=status.HTTP_201_CREATED)

