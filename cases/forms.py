from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.forms import inlineformset_factory, BaseInlineFormSet
from .models import Case, Plan, Marker


class CaseForm(forms.ModelForm):
    class Meta:
        model = Case
        fields = ['mrn', 'patient_name', 'clinical_notes']
        widgets = {
            'mrn': forms.TextInput(attrs={
                'class': 'form-input', 'placeholder': 'e.g. 123456789', 'autofocus': True
            }),
            'patient_name': forms.TextInput(attrs={
                'class': 'form-input', 'placeholder': 'e.g. Juan dela Cruz'
            }),
            'clinical_notes': forms.Textarea(attrs={
                'class': 'form-input', 'rows': 3, 'placeholder': 'Optional clinical notes...'
            }),
        }
        labels = {
            'mrn': 'MRN',
            'patient_name': 'Patient Name',
            'clinical_notes': 'Clinical Notes (optional)',
        }


class PlanForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ['title', 'details']  # label/order are auto-assigned
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Counselling'}),
            'details': forms.Textarea(attrs={
                'class': 'form-input', 'rows': 2, 'placeholder': 'Plan details...'
            }),
        }
        labels = {
            'title': 'Title',
            'details': 'Details',
        }


class BasePlanFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        # no extra validation; empty plans are ignored on save in the view

PlanFormSet = inlineformset_factory(
    Case, Plan, form=PlanForm, formset=BasePlanFormSet,
    extra=3, can_delete=True, min_num=0, validate_min=False
)


class CaseTypeForm(forms.ModelForm):
    class Meta:
        model = Case
        fields = ['case_type']
        widgets = {
            'case_type': forms.RadioSelect(),
        }
        labels = {
            'case_type': 'Case type',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['case_type'].required = True
        # Remove the implicit blank "---------" choice; only Breast/Thyroid should be shown.
        self.fields['case_type'].choices = [
            (value, label) for value, label in self.fields['case_type'].choices if value
        ]

    def clean_case_type(self):
        value = self.cleaned_data.get('case_type')
        if value not in ('breast', 'thyroid'):
            raise forms.ValidationError('Please select Breast or Thyroid.')
        return value


class MarkerForm(forms.ModelForm):
    class Meta:
        model = Marker
        fields = ['image_key', 'x_percent', 'y_percent', 'name', 'size', 'details', 'grade']
        widgets = {
            'image_key': forms.HiddenInput(),
            'x_percent': forms.HiddenInput(),
            'y_percent': forms.HiddenInput(),
            'name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Fibroadenoma', 'required': True}),
            'size': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. 5mm'}),
            'details': forms.Textarea(attrs={'class': 'form-input', 'rows': 2, 'placeholder': 'Details...'}),
            'grade': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. Grade 1 / BIRADS 2'}),
        }
        labels = {
            'name': 'Marker Name / Finding',
            'size': 'Size',
            'details': 'Details',
            'grade': 'Class / Grade',
        }


class UserCreateForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'password1', 'password2']
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'e.g. dr_smith',
                'autofocus': True,
            }),
        }
        labels = {
            'username': 'Username',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({
            'class': 'form-input',
            'placeholder': 'Password',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-input',
            'placeholder': 'Confirm password',
        })
        self.fields['password1'].label = 'Password'
        self.fields['password2'].label = 'Confirm password'
