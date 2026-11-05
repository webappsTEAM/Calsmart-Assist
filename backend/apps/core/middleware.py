import uuid
import time
import logging
from django.http import JsonResponse
from django.db.utils import OperationalError

logger = logging.getLogger(__name__)

class CorrelationIdMiddleware:
    """Attaches a unique X-Correlation-ID to every request for tracing and structured logging."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        correlation_id = request.headers.get('X-Correlation-ID', str(uuid.uuid4()))
        request.correlation_id = correlation_id
        response = self.get_response(request)
        response['X-Correlation-ID'] = correlation_id
        return response

class JsonExceptionMiddleware:
    """
    Catches unhandled exceptions on /api/ endpoints and always returns structured JSON instead of HTML.
    Handles SQLite database locks gracefully with auto-retry.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        max_retries = 3
        for attempt in range(max_retries):
            try:
                return self.get_response(request)
            except OperationalError as exc:
                if 'locked' in str(exc).lower() and attempt < max_retries - 1:
                    time.sleep(0.15 * (attempt + 1))
                    continue
                logger.error(f"Database operational error on {request.path}: {exc}", exc_info=True)
                if request.path.startswith('/api/'):
                    return JsonResponse({
                        'error': 'Database is momentarily busy. Please try again.',
                        'detail': str(exc)
                    }, status=503)
                raise
            except Exception as exc:
                logger.error(f"Unhandled exception on {request.path}: {exc}", exc_info=True)
                if request.path.startswith('/api/'):
                    return JsonResponse({
                        'error': 'An internal server error occurred.',
                        'detail': str(exc)
                    }, status=500)
                raise
