
from django.contrib import admin
from .models import Student, Attempt, StudentAnswer

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "department",
        "whatsapp_number",
        "created_at",
    )
    search_fields = (
        "full_name",
        "department",
        "whatsapp_number",
    )
    list_filter = ("department", "created_at")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)


class StudentAnswerInline(admin.TabularInline):
    model = StudentAnswer
    extra = 0
    autocomplete_fields = ("question", "selected_option")


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "quiz",
        "score",
        "started_at",
        "deadline",
        "is_submitted",
        "submitted_at",
    )
    search_fields = (
        "student__full_name",
        "student__department",
        "quiz__title",
        "quiz__code",
    )
    list_filter = (
        "is_submitted",
        "quiz",
        "started_at",
    )
    readonly_fields = (
        "token",
        "started_at",
        "deadline",
        "submitted_at",
    )
    autocomplete_fields = ("student", "quiz")
    inlines = [StudentAnswerInline]
    ordering = ("-started_at",)


@admin.register(StudentAnswer)
class StudentAnswerAdmin(admin.ModelAdmin):
    list_display = (
        "attempt",
        "question",
        "selected_option",
    )
    search_fields = (
        "attempt__student__full_name",
        "question__text",
    )
    list_filter = ("attempt__quiz",)
    autocomplete_fields = (
        "attempt",
        "question",
        "selected_option",
    )
