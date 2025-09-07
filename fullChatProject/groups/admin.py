from django.contrib import admin
from django.utils.html import format_html

from .models import Group


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    model = Group
    list_display = ('id', 'avatar_preview', 'name', 'owner', 'created_at')
    search_fields = ('name',)
    ordering = ('name',)

    fieldsets = (
        ('Group Info', {'fields': ('name', 'owner', 'avatar', 'avatar_preview', 'members')}),
        ('Status', {'fields': ('is_active',)}),
    )
    readonly_fields = ('avatar_preview', 'created_at', 'updated_at')

    def avatar_preview(self, obj):
        if obj.avatar:
            return format_html('<img src="{}" width="60" height="60" style="border-radius:20%; object-fit:cover;" />',
                               obj.avatar.url)
        return "-"

    def save_model(self, request, obj, form, change):
        print(
            f"Saving Group, avatar changed: {'avatar' in form.changed_data}, avatar: {form.cleaned_data.get('avatar')}")  # Debug log
        if form.is_valid() and 'avatar' in form.changed_data and form.cleaned_data['avatar']:
            obj.avatar = form.cleaned_data['avatar']
        super().save_model(request, obj, form, change)

    avatar_preview.short_description = "Avatar Preview"