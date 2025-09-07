import logging
import uuid

from django.db import models

from users.models import CustomUser, generate_avatar_filename, process_avatar_image
from django.dispatch import receiver
from django.db.models.signals import pre_save

logger = logging.getLogger(__name__)

# Groups
class Group(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='owned_groups')
    name = models.CharField(max_length=150, unique=True)
    members = models.ManyToManyField(CustomUser, related_name='group_members', blank=True)
    avatar = models.ImageField(upload_to=generate_avatar_filename, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Group'
        verbose_name_plural = 'Groups'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)  # Save first to ensure the group exists
        # Add owner to members if not already included
        if self.owner not in self.members.all():
            self.members.add(self.owner)


@receiver(pre_save, sender=Group)
def process_group_avatar(sender, instance, **kwargs):
    if instance.avatar and hasattr(instance.avatar, 'file'):
        try:
            # Check if avatar is being updated
            if instance.pk:
                try:
                    old_instance = sender.objects.get(pk=instance.pk)
                    if old_instance.avatar != instance.avatar:
                        # Avatar has changed, process it
                        processed_avatar, content_type = process_avatar_image(instance.avatar.file)
                        instance.avatar.save(
                            instance.avatar.name,
                            processed_avatar,
                            save=False
                        )
                        logger.info(f"Processed group avatar for {instance.name}")
                except sender.DoesNotExist:
                    pass
            else:
                # New instance, process the avatar
                processed_avatar, content_type = process_avatar_image(instance.avatar.file)
                instance.avatar.save(
                    instance.avatar.name,
                    processed_avatar,
                    save=False
                )
                logger.info(f"Processed new group avatar for {instance.name}")
        except Exception as e:
            logger.error(f"Error processing group avatar: {e}")