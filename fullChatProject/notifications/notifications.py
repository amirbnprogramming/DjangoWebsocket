import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from custom_messages.models import Message
from custom_messages.serializers import MessageSerializer
from notifications.models import Notification
from users.models import CustomUser
from websocketChatProject import settings

logger = logging.getLogger(__name__)


def create_notification(recipient, action_type, message):
    """Create a single notification for the recipient (pure function)."""
    return Notification(
        recipient=recipient,
        notification_type=action_type,
        group=None,  # No group for contact actions
        private_chat=None,  # No message for private_chat actions
        message=message,
        created_at=timezone.now(),
        is_read=False
    )


def send_websocket_message(group_name, message_type, payload):
    """Send a WebSocket message to the specified group (pure function)."""
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        group_name,
        {
            'type': message_type,
            'payload': payload
        }
    )


def notify_contact_action(user, contact, action_type):
    """
    Creates a notification for contact addition or removal for the acting user only.
    Sends WebSocket messages for notification and contact update.

    Parameters:
    - user: CustomUser instance of the user performing the action.
    - contact: CustomUser instance of the contact being added or removed.
    - action_type: Either 'CONTACT_ADD' or 'CONTACT_REMOVE'.

    Raises:
    - ValidationError: If inputs are invalid or users don't exist.

    Returns:
    - str: ID of the created notification.
    """
    if action_type not in ['CONTACT_ADD', 'CONTACT_REMOVE']:
        raise ValidationError("Invalid action_type. Must be 'CONTACT_ADD' or 'CONTACT_REMOVE'.")

    if not isinstance(user, CustomUser) or not isinstance(contact, CustomUser):
        raise ValidationError("Invalid user or contact provided.")

    try:
        user = CustomUser.objects.get(id=user.id, is_active=True)
        contact = CustomUser.objects.get(id=contact.id, is_active=True)
    except CustomUser.DoesNotExist:
        raise ValidationError("User or contact does not exist.")

    with transaction.atomic():
        # Create system message
        message_content = (
            f"{contact.username} has been added to your contacts."
            if action_type == 'CONTACT_ADD'
            else f"{contact.username} has been removed from your contacts."
        )

        message = Message(
            sender=None,
            message_type='SYSTEM',
            timestamp=timezone.now()
        )
        message.set_content(message_content)
        message.save()

        # Serialize message using MessageSerializer
        message_serializer = MessageSerializer(message)
        serialized_message = message_serializer.data


        # Create notification for user only
        notification = create_notification(user, action_type, message)
        notification.save()

        # Prepare WebSocket messages
        notification_payload = {
            'type': 'notification',
            'id': str(notification.id),
            'message': serialized_message,
            'timestamp': notification.created_at.isoformat(),
            'notification_type': action_type,
            'is_read': notification.is_read
        }

        contact_update_payload = {
            'type': 'contact_update',
            'action': 'add' if action_type == 'CONTACT_ADD' else 'remove',
            'contact_id': str(contact.id),
            'username': contact.username,
            'avatar_url': contact.avatar.url if contact.avatar else f'http://127.0.0.1:8000{settings.DEFAULT_USER_AVATAR}',
            'full_name': contact.get_full_name(),
            'is_online': contact.is_online
        }

        # Send WebSocket messages to user's notification group
        group_name = f'notifications_{user.id}'
        send_websocket_message(group_name, 'send_notification', notification_payload)
        send_websocket_message(group_name, 'send_contact_update', contact_update_payload)

        logger.info(
            f"Notification created for {action_type} for user {user.username} "
            f"with contact {contact.username}. Notification ID: {notification.id}"
        )

        return str(notification.id)


def delete_notification(user, notification_id):
    """
    Deletes a notification for the given user and sends a WebSocket update.

    Parameters:
    - user: CustomUser instance of the user deleting the notification.
    - notification_id: UUID of the notification to delete.

    Raises:
    - ValidationError: If the notification doesn't exist or doesn't belong to the user.

    Returns:
    - str: ID of the deleted notification.
    """
    if not isinstance(user, CustomUser):
        raise ValidationError("Invalid user provided.")

    try:
        user = CustomUser.objects.get(id=user.id, is_active=True)
        notification = Notification.objects.get(id=notification_id, recipient=user)
    except CustomUser.DoesNotExist:
        raise ValidationError("User does not exist.")
    except Notification.DoesNotExist:
        raise ValidationError("Notification does not exist or does not belong to the user.")

    with transaction.atomic():
        notification_id = str(notification.id)
        notification.delete()

        notification_delete_payload = {
            'type': 'notification_delete',
            'notification_id': notification_id
        }

        group_name = f'notifications_{user.id}'
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                'type': 'send_notification_delete',
                'payload': notification_delete_payload
            }
        )

        logger.info(f"Notification {notification_id} deleted for user {user.username}")
        return notification_id