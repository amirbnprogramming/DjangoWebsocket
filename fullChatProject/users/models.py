import io
import logging
import os
from datetime import datetime

from PIL import Image
from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.core.files.base import ContentFile
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.utils import timezone

# Generate or load encryption key
fernet = Fernet(settings.ENCRYPTION_KEY)

# Create logger
logger = logging.getLogger(__name__)


# Function to generate dynamic avatar filename
def generate_avatar_filename(instance, filename):
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    extension = os.path.splitext(filename)[1]
    # Use 'temp' if id is None (will be fixed in post_save)
    if instance.__class__.__name__ == 'Group' or instance.__class__.__name__ == 'PrivateChat':
        return os.path.join('src/avatars/chats/', f"{instance.id or 'temp'}-{timestamp}{extension}")
    else:
        user_id = instance.id or 'temp'
        return os.path.join('src/avatars/users/', f"{instance.username}-{user_id}-{timestamp}{extension}")


# Function to process avatar image
def process_avatar_image(avatar_file):
    try:
        # Open the image
        image = Image.open(avatar_file)
        width, height = image.size
        logger.debug(f"Processing image: Original size {width}x{height}")

        # Find the largest 1:1 square in the center
        size = min(width, height)
        left = (width - size) // 2
        top = (height - size) // 2
        right = left + size
        bottom = top + size

        # Crop the image to a square
        cropped_image = image.crop((left, top, right, bottom))

        # Resize to 200x200 pixels
        resized_image = cropped_image.resize((200, 200), Image.LANCZOS)
        logger.debug("Image cropped and resized to 200x200")

        # Save the image in the appropriate format
        output = io.BytesIO()
        if image.format == 'PNG':
            resized_image.save(output, format='PNG')
            content_type = 'image/png'
            extension = '.png'
        else:
            resized_image.save(output, format='JPEG', quality=95)
            content_type = 'image/jpeg'
            extension = '.jpg'

        # Create a new file for storage
        output.seek(0)
        return ContentFile(output.read(), name=f"processed{extension}"), content_type
    except Exception as e:
        logger.error(f"Error processing image: {e}")
        raise



# Generic post_save signal to rename avatar file if it contains 'temp'
@receiver(post_save)
def rename_avatar_after_save(sender, instance, created, **kwargs):
    if hasattr(instance, 'avatar') and instance.avatar and 'temp' in instance.avatar.name:
        print(f"post_save triggered for {sender.__name__}, renaming avatar with 'temp'")  # Debug log
        old_path = instance.avatar.path
        new_filename = generate_avatar_filename(instance, os.path.basename(old_path)).replace('temp', str(instance.id))
        new_path = os.path.join(os.path.dirname(old_path), os.path.basename(new_filename))

        # Rename file on filesystem
        if os.path.exists(old_path):
            os.rename(old_path, new_path)
            print(f"Renamed avatar from {old_path} to {new_path}")  # Debug log

        # Update avatar field in database
        instance.avatar.name = new_filename
        instance.save(update_fields=['avatar'])


# User manager class
class CustomUserManager(BaseUserManager):
    def create_user(self, username, password=None, avatar=None, **extra_fields):
        if not username:
            raise ValueError("UserName is necessary.")

        # Create user instance without saving
        user = self.model(username=username, **extra_fields)
        user.set_password(password)

        # Save user first to generate ID
        user.save()

        # Handle avatar if provided
        if avatar:
            # The upload_to function and pre_save signal will handle the filename and processing
            user.avatar.save(avatar.name, avatar)
            user.save()

        return user

    def create_superuser(self, username, password=None, avatar=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(username, password, avatar, **extra_fields)


# User model
class CustomUser(AbstractBaseUser, PermissionsMixin):
    username_validator = RegexValidator(
        regex=r'^[a-zA-Z0-9_.-]+$',
        message='Username can only contain letters, numbers, underscores, dots, and hyphens.',
    )

    id = models.AutoField(primary_key=True)
    username = models.CharField(
        max_length=150,
        unique=True,
        validators=[username_validator],
        verbose_name="Username",
        help_text="Should be unique and contain only letters, numbers, underscores, dots, and hyphens."
    )
    email = models.EmailField(unique=True, verbose_name="Email", max_length=255, db_index=True)
    first_name = models.CharField(max_length=150, verbose_name="first name")
    last_name = models.CharField(max_length=150, verbose_name="last name")
    avatar = models.ImageField(
        upload_to=generate_avatar_filename,
        null=True,
        blank=True,
        editable=True,
        verbose_name="avatar"
    )

    contacts = models.ManyToManyField(
        'self',
        symmetrical=False,
        blank=True,
        verbose_name="Contacts",
        help_text="Select other users as contacts."
    )

    is_staff = models.BooleanField(default=False, verbose_name="staff status")
    is_superuser = models.BooleanField(default=False, verbose_name="is_superuser status")
    is_active = models.BooleanField(default=True)
    is_online = models.BooleanField(default=False)

    date_joined = models.DateTimeField(default=timezone.now)

    objects = CustomUserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email', 'first_name', 'last_name']

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return f"{self.username}"

    def get_full_name(self):
        return f"{self.first_name} - {self.last_name}"


class PasswordResetRequest(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='password_reset_requests')
    token = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Password Reset Request"
        verbose_name_plural = "Password Reset Requests"

    def __str__(self):
        return f"Reset request for {self.user.username} at {self.created_at}"


@receiver(pre_save, sender=CustomUser)
def process_user_avatar(sender, instance, **kwargs):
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
                        logger.info(f"Processed user avatar for {instance.username}")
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
                logger.info(f"Processed new user avatar for {instance.username}")
        except Exception as e:
            logger.error(f"Error processing user avatar: {e}")