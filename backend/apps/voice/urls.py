from django.urls import path
from .views import ConfigView, TranscribeView, SynthesizeView

urlpatterns = [
    path('config/', ConfigView.as_view()),
    path('transcribe/', TranscribeView.as_view()),
    path('synthesize/', SynthesizeView.as_view()),
]
