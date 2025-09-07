import uuid

from django.db import models

from users.models import CustomUser


# Private Chat
class PrivateChat(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_1 = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='private_chats1')
    user_2 = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='private_chats2')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('user_1', 'user_2')
        verbose_name = 'Private Chat'
        verbose_name_plural = 'Private Chats'
        indexes = [
            models.Index(fields=['user_1', 'user_2']),
            models.Index(fields=['created_at']),
        ]

    def save(self, *args, **kwargs):
        # Ensure user_1 has smaller ID than user_2 for uniqueness
        if self.user_1.id > self.user_2.id:
            self.user_1, self.user_2 = self.user_2, self.user_1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Chat between {self.user_1.username} and {self.user_2.username}"