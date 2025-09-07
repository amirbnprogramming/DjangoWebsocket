import base64
import logging
import uuid

from cryptography.fernet import Fernet
from django.conf import settings
from django.db import models
from django.utils import timezone

from groups.models import Group
from private_chats.models import PrivateChat
from users.models import CustomUser

# Generate or load encryption key
fernet = Fernet(settings.ENCRYPTION_KEY)
logger = logging.getLogger(__name__)


# Message
class Message(models.Model):
    MESSAGE_TYPES = (
        ('TEXT', 'Text'),
        ('SYSTEM', 'System'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='messages',null=True)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, null=True, blank=True, related_name='messages')
    private_chat = models.ForeignKey(PrivateChat, on_delete=models.CASCADE, null=True, blank=True, related_name='messages')
    content = models.TextField()  # Encrypted content
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default='TEXT')
    is_active = models.BooleanField(default=True)
    timestamp = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['group', 'timestamp']),
            models.Index(fields=['private_chat', 'timestamp']),
            models.Index(fields=['sender']),
        ]

    def __str__(self):
        return f"{self.sender}: {self.get_content()} ({self.timestamp})"

    def set_content(self, raw_content):
        logger.info(f"Encrypting content: {raw_content}")
        encrypted = fernet.encrypt(raw_content.encode())
        encoded = base64.urlsafe_b64encode(encrypted).decode()
        logger.info(f"Encrypted and encoded content: {encoded}")
        self.content = encoded

    def get_content(self):
        if not self.content:
            logger.warning("No content to decrypt")
            return ''
        try:
            logger.info(f"Decoding Base64 content: {self.content}")
            decoded = base64.urlsafe_b64decode(self.content)
            logger.info(f"Decrypting decoded content")
            decrypted = fernet.decrypt(decoded)
            result = decrypted.decode()
            logger.info(f"Decrypted content: {result}")
            return result
        except Exception as e:
            logger.error(f"Failed to decrypt message {self.id}: {e}")
            return '[Encrypted content not available]'

    def save(self, *args, **kwargs):
        if self.message_type == 'TEXT' and not self.content.startswith('encrypted:'):
            self.set_content(self.content)
        super().save(*args, **kwargs)
