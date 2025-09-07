from django.contrib import admin
from django import forms
from django.utils.html import format_html
from .models import CustomUser


# Custom form to manage users
class CustomUserAdminForm(forms.ModelForm):
    password_change = forms.CharField(
        label='Password',
        help_text='Enter a new password to change it. Leave blank to keep the current password.',
        widget=forms.PasswordInput,  # Show hidden password
        required=False
    )

    class Meta:
        model = CustomUser
        fields = '__all__'


@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    form = CustomUserAdminForm
    model = CustomUser
    list_display = ('id', 'avatar_preview', 'first_name', 'last_name', 'username')
    search_fields = ('username', 'first_name', 'last_name')
    ordering = ('username',)

    fieldsets = (
        ('User Info', {'fields': ('username', 'email', 'first_name', 'last_name', 'avatar', 'avatar_preview')}),
        ('Permissions', {'fields': ('is_staff', 'is_superuser')}),
        ('Password', {'fields': ('password_change',)}),
    )
    readonly_fields = ('avatar_preview',)

    def avatar_preview(self, obj):
        if obj.avatar:
            return format_html('<img src="{}" width="60" height="60" style="border-radius:20%; object-fit:cover;" />',
                               obj.avatar.url)
        return "-"

    def save_model(self, request, obj, form, change):
        # password changing handling
        if form.is_valid() and 'password_change' in form.changed_data and form.cleaned_data['password_change']:
            obj.set_password(form.cleaned_data['password_change'])  # hashing password
        # avatar handling
        if form.is_valid() and 'avatar' in form.changed_data and form.cleaned_data['avatar']:
            obj.avatar = form.cleaned_data['avatar']
        super().save_model(request, obj, form, change)

    avatar_preview.short_description = "Avatar Preview"