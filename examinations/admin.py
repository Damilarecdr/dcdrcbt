
from django.contrib import admin
from .models import Quiz, Question, Option


# Options displayed inside each question
class OptionInline(admin.TabularInline):
    model = Option
    extra = 4
    fields = ("label", "text", "is_correct")


# Questions displayed inside each quiz
class QuestionInline(admin.StackedInline):
    model = Question
    extra = 1
    fields = ("text", "marks", "position")
    show_change_link = True


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "course",
        "duration_minutes",
        "total_marks",
        "pass_mark",
        "is_published",
        "starts_at",
        "ends_at",
    )

    list_filter = (
        "course",
        "is_published",
        "allow_retake",
        "show_result_immediately",
    )

    search_fields = ("title", "course__title")
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)

    fieldsets = (
        ("Quiz Information", {
            "fields": ("course", "title", "instructions")
        }),
        ("Quiz Settings", {
            "fields": (
                "duration_minutes",
                "total_marks",
                "pass_mark",
                "allow_retake",
                "show_result_immediately",
            )
        }),
        ("Availability", {
            "fields": ("starts_at", "ends_at", "is_published")
        }),
        ("System Information", {
            "fields": ("created_at",)
        }),
    )

    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "quiz", "marks", "position")
    list_filter = ("quiz",)
    search_fields = ("text", "quiz__title")
    ordering = ("quiz", "position")

    inlines = [OptionInline]


@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    list_display = ("text", "question", "is_correct", "label")
    list_filter = ("is_correct", "question__quiz")
    search_fields = ("text", "question__text")
