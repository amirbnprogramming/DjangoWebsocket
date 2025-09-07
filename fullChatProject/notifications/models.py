from django.db import models

from groups.models import Group
from custom_messages.models import Message
from private_chats.models import PrivateChat
from users.models import CustomUser
from django.utils import timezone
import uuid


# Notification
class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('MESSAGE', 'New Message'),
        ('GROUP_JOIN', 'Group Join'),
        ('GROUP_LEAVE', 'Group Leave'),
        ('GROUP_DELETE', 'Group Delete'),
        ('CHAT_DELETE', 'Chat Delete'),
        ('CHAT_CREATE', 'Chat Create'),
        ('CONTACT_ADD', 'Contact Add'),
        ('CONTACT_REMOVE', 'Contact Remove'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, null=True, blank=True)
    private_chat = models.ForeignKey(PrivateChat, on_delete=models.CASCADE, null=True, blank=True)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    is_read = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.notification_type} for {self.recipient}"
