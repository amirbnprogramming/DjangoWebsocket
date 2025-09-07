from django.contrib import admin

from notifications.models import Notification


# Register your models here.

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    model = Notification
    list_display = ('id', 'recipient', 'notification_type', 'group', 'private_chat', 'message', 'created_at', 'is_read')
    search_fields = ('recipient__username', 'notification_type')
    ordering = ('-created_at',)
    list_filter = ('notification_type', 'is_read')

    fieldsets = (
        ('Notification Info', {'fields': ('recipient', 'notification_type', 'group', 'private_chat', 'message')}),
        ('Status', {'fields': ('is_read',)}),
    )
    readonly_fields = ('created_at',)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('recipient', 'group', 'private_chat', 'message')
