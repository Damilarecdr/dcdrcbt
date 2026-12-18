
from django import forms
from .models import Quiz


class QuizForm(forms.ModelForm):

    class Meta:
        model = Quiz

        fields = [
            "course",
            "title",
            "instructions",
            "duration_minutes",
            "questions_to_show",
            "starts_at",
            "ends_at",
            "total_marks",
            "pass_mark",
            "is_published",
            "allow_retake",
            "show_result_immediately",
        ]

        widgets = {
            "starts_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}
            ),
            "ends_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}
            ),
            "instructions": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Enter examination instructions..."
                }
            ),
            "questions_to_show": forms.NumberInput(
                attrs={
                    "min": 1,
                    "placeholder": "e.g. 30"
                }
            ),
            "duration_minutes": forms.NumberInput(
                attrs={"min": 1}
            ),
            "total_marks": forms.NumberInput(
                attrs={"min": 0}
            ),
            "pass_mark": forms.NumberInput(
                attrs={"min": 0}
            ),
        }

    def clean_questions_to_show(self):
        count = self.cleaned_data.get("questions_to_show")

        if count is None or count < 1:
            raise forms.ValidationError(
                "The number of questions must be at least 1."
            )

        return count

    def clean(self):
        cleaned_data = super().clean()

        questions_to_show = cleaned_data.get("questions_to_show")
        is_published = cleaned_data.get("is_published")

        if questions_to_show and is_published:
            available_questions = (
                self.instance.questions.count()
                if self.instance.pk
                else 0
            )

            if available_questions < questions_to_show:
                raise forms.ValidationError(
                    f"This quiz requires {questions_to_show} questions, "
                    f"but currently has only {available_questions}. "
                    "Add more questions before publishing."
                )

        return cleaned_data
