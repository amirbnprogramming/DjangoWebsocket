from django.contrib import admin

from private_chats.models import PrivateChat


@admin.register(PrivateChat)
class PrivateChatAdmin(admin.ModelAdmin):
    model = PrivateChat
    list_display = ('id', 'user_1', 'user_2', 'created_at', 'is_active')
    search_fields = ('user_1__username', 'user_2__username')
    ordering = ('created_at',)
    list_filter = ('is_active',)

    fieldsets = (
        ('Chat Info', {'fields': ('user_1', 'user_2')}),
        ('Status', {'fields': ('is_active',)}),
    )
    readonly_fields = ('created_at', 'updated_at')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user_1', 'user_2')

    def save_model(self, request, obj, form, change):
        if form.is_valid():
            if obj.user_1.id > obj.user_2.id:
                obj.user_1, obj.user_2 = obj.user_2, obj.user_1
        super().save_model(request, obj, form, change)
