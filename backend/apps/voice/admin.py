from django.contrib import admin
from .models import SpeechVocabularyTerm


@admin.register(SpeechVocabularyTerm)
class SpeechVocabularyTermAdmin(admin.ModelAdmin):
    list_display = ('canonical', 'kind', 'language', 'enabled')
    list_filter = ('kind', 'language', 'enabled')
    search_fields = ('canonical',)
