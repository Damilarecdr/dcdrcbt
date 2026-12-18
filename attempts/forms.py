from django import forms
from .models import Student
class StudentDetailsForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ["full_name", "department", "whatsapp_number"]
        widgets = {"full_name": forms.TextInput(attrs={"placeholder": "Your full name"}),
                   "department": forms.TextInput(attrs={"placeholder": "Your department"}),
                   "whatsapp_number": forms.TextInput(attrs={"placeholder": "e.g. 08012345678"})}
