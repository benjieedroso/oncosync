from django.contrib import admin
from .models import Case, Plan, Marker


class PlanInline(admin.TabularInline):
    model = Plan
    extra = 0


class MarkerInline(admin.TabularInline):
    model = Marker
    extra = 0
    readonly_fields = ('created_at',)


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ('mrn', 'patient_name', 'case_type', 'created_by', 'created_at')
    list_filter = ('case_type', 'created_at')
    search_fields = ('mrn', 'patient_name')
    inlines = [PlanInline, MarkerInline]
