from django import forms
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm

from users.models import CustomUser


class RegisterForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control mb-2 passwordinput',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        }),
        min_length=8)

    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control mb-2 passwordinput',
            'placeholder': 'Re enter your password',
            'autocomplete': 'current-password',
        }),
        label="Confirm Password"
    )

    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'first_name', 'last_name', 'avatar']
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control mb-2',
                'placeholder': 'Enter your username',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control mb-2',
                'placeholder': 'Enter your email',
            }),
            'first_name': forms.TextInput(attrs={
                'class': 'form-control mb-2',
                'placeholder': 'Enter your first name',
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-control mb-2',
                'placeholder': 'Enter your last name',
            }),
            'avatar': forms.FileInput(attrs={
                'class': 'form-control mb-2',
            }),
        }

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if CustomUser.objects.filter(username=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")
        return cleaned_data


class LoginForm(forms.Form):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control mb-2 ',
            'placeholder': 'Enter your username',
        }))

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control mb-2 passwordinput',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        }),
        label="Password"
    )


class ResetPasswordRequestForm(PasswordResetForm):
    email = forms.CharField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control mb-2',
            'placeholder': 'Enter your email',
        }),
        max_length=255,
        required=True,
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if not CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError("No user is associated with this email.")
        return email


class ResetPasswordForm(SetPasswordForm):
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control mb-2 passwordinput',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        })
        , label="New Password", min_length=8)

    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control mb-2 passwordinput',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        })
        , label="New Password", min_length=8)

    def clean(self):
        cleaned_data = super().clean()
        new_password1 = cleaned_data.get('new_password1')
        new_password2 = cleaned_data.get('new_password2')

        if new_password1 and new_password2 and new_password1 != new_password2:
            raise forms.ValidationError("The two password fields didn't match.")
        return cleaned_data
