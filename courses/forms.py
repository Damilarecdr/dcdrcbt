from django import forms
from .models import Course
class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["code", "title", "description", "is_published"]
