from django.contrib import admin

from custom_messages.models import Message


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    model = Message
    list_display = ('id', 'sender', 'group', 'private_chat', 'message_type', 'timestamp', 'is_active')
    search_fields = ('sender__username', 'content')
    ordering = ('-timestamp',)
    list_filter = ('message_type', 'is_active')

    fieldsets = (
        ('Message Info', {'fields': ('sender', 'group', 'private_chat', 'message_type', 'content')}),
        ('Status', {'fields': ['is_active']}),
    )
    readonly_fields = ('timestamp', 'updated_at')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('sender', 'group', 'private_chat')

    def save_model(self, request, obj, form, change):
        if form.is_valid() and 'content' in form.changed_data and obj.message_type == 'TEXT':
            obj.set_content(form.cleaned_data['content'])
        super().save_model(request, obj, form, change)

