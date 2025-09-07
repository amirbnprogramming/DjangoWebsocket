import logging

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from custom_messages.models import Message
from custom_messages.serializers import MessageSerializer
from notifications.models import Notification
from users.models import CustomUser

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

logger = logging.getLogger(__name__)


def notify_group_action(group, action_type, new_member_username=None):
    """
    Creates a system message for group creation or member addition and sends notifications to all group members except the owner.

    Parameters:
    - group_id: UUID of the group.
    - action_type: Either 'GROUP_CREATE' or 'MEMBER_ADD'.
    - owner_username: Username of the group owner who performs the action.
    - new_member_username: Username of the newly added member (for MEMBER_ADD action, optional).

    Raises:
    - ValidationError: If inputs are invalid or group/owner doesn't exist.
    """
    if action_type not in ['GROUP_CREATE', 'MEMBER_ADD']:
        raise ValidationError("Invalid action_type. Must be 'GROUP_CREATE' or 'MEMBER_ADD'.")
    if action_type == 'MEMBER_ADD' and not new_member_username:
        raise ValidationError("new_member_username is required for MEMBER_ADD action.")

    with transaction.atomic():
        # Create system message
        message_content = (
            f"Group '{group.name}' created by {group.owner.username}."
            if action_type == 'GROUP_CREATE'
            else f"User {new_member_username} added to group by {group.owner.username}."
        )
        message = Message(
            sender=None,
            group=group,
            message_type='SYSTEM',
            timestamp=timezone.now()
        )
        message.set_content(message_content)
        message.save()

        # Determine notification recipients (all members except the owner)
        # recipients = group.members.exclude(id=owner.id)
        recipients = group.members.all()

        # Create notifications
        notifications = [
            Notification(
                recipient=recipient,
                notification_type='GROUP_CREATE' if action_type == 'GROUP_CREATE' else 'GROUP_JOIN',
                group=group,
                message=message,
                created_at=timezone.now(),
                is_read=False
            )
            for recipient in recipients
        ]
        Notification.objects.bulk_create(notifications)

        logger.info(
            f"System message {message.id} created for {action_type} in group {group.name}. "
            f"Sent {len(notifications)} notifications."
        )

    return message


def notify_private_chat_action(private_chat, action_type):
    """
    Creates a system message for private chat creation and sends notifications to both users.

    Parameters:
    - private_chat: PrivateChat instance
    - action_type: Must be 'PRIVATE_CHAT_CREATE'

    Raises:
    - ValidationError: If inputs are invalid or users don't exist

    Returns:
    - Message: The created system message
    """
    if action_type not in ['PRIVATE_CHAT_CREATE', 'PRIVATE_CHAT_REMOVE']:
        raise ValidationError("Invalid action_type. Must be 'PRIVATE_CHAT_CREATE' or 'PRIVATE_CHAT_REMOVE'.")

    with transaction.atomic():
        # Create system message
        if action_type == 'PRIVATE_CHAT_CREATE':
            message_content = f"Chat between {private_chat.user_1.username} and {private_chat.user_2.username} is created ."
        elif action_type == 'PRIVATE_CHAT_REMOVE':
            message_content = f"Chat between {private_chat.user_1.username} and {private_chat.user_2.username} is removed ."

        # Create system message
        message = Message(
            sender=None,  # System message, no specific sender
            private_chat=private_chat if action_type == 'PRIVATE_CHAT_CREATE' else None,
            message_type='SYSTEM',
            timestamp=timezone.now()
        )
        message.set_content(message_content)
        message.save()

        # Create notifications for both users
        notifications = [
            Notification(
                recipient=user,
                notification_type='PRIVATE_CHAT_CREATE' if action_type == 'PRIVATE_CHAT_CREATE' else 'PRIVATE_CHAT_REMOVE',
                private_chat=private_chat if action_type == 'PRIVATE_CHAT_CREATE' else None,
                message=message,
                created_at=timezone.now(),
                is_read=False
            )
            for user in [private_chat.user_1, private_chat.user_2]
        ]
        Notification.objects.bulk_create(notifications)

        logger.info(
            f"System message {message.id} created for {action_type} in private chat "
            f"between {private_chat.user_1.username} and {private_chat.user_2.username}. "
            f"Sent {len(notifications)} notifications."
        )

    return message


def notify_new_message(message):
    if message.group:

        with transaction.atomic():
            # Create notifications for group members (except sender)
            recipients = message.group.members.exclude(id=message.sender.id)
            if message.group.owner != message.sender:
                recipients = recipients | CustomUser.objects.filter(id=message.group.owner.id)

            notifications = [
                Notification(
                    recipient=recipient,
                    notification_type='NEW_MESSAGE',
                    group=message.group,
                    message=message,
                    is_read=False
                )
                for recipient in recipients
            ]
            Notification.objects.bulk_create(notifications)


    elif message.private_chat:
        # Private chat message - notify the other user
        other_user = message.private_chat.user_1 if message.private_chat.user_2 == message.sender else message.private_chat.user_2

        with transaction.atomic():

            # Create notification for the other user
            Notification.objects.create(
                recipient=other_user,
                notification_type='NEW_MESSAGE',
                private_chat=message.private_chat,
                message=message,
                created_at=timezone.now(),
                is_read=False
            )





        # window.handleUserStatusUpdate = function (message) {
        #     console.log('📩 Received user_status_update message:', message);
        #
        #     // بررسی ساختار پیام
        #     if (!message.user_id || typeof message.is_online === 'undefined') {
        #         console.error('❌ Invalid user_status_update message format:', message);
        #         return;
        #     }
        #
        #     console.log(`🔄 Updating status for user_id: ${message.user_id}, is_online: ${message.is_online}`);
        #
        #     // به‌روزرسانی contactsData
        #     let newContactsData = [...config.contactsData];
        #     const contactIndex = newContactsData.findIndex(contact => contact.id === Number(message.user_id));
        #     if (contactIndex !== -1) {
        #         console.log(`✅ Found contact with ID ${message.user_id}. Updating is_online to ${message.is_online}`);
        #         newContactsData[contactIndex].is_online = message.is_online;
        #         config.contactsData = newContactsData;
        #         console.log('📋 Updated contactsData:', config.contactsData);
        #         if (window.isShowingContacts) {
        #             console.log('🎨 Rendering contacts due to status update');
        #             renderContacts(newContactsData);
        #         } else {
        #             console.log('⏩ Skipped rendering contacts because isShowingContacts is false');
        #         }
        #     } else {
        #         console.warn(`⚠️ Contact with ID ${message.user_id} not found in contactsData`);
        #     }
        #
        #     // به‌روزرسانی privateChatsData
        #     let newPrivateChatsData = [...config.privateChatsData];
        #     const chatIndex = newPrivateChatsData.findIndex(chat => chat.other_user.id === Number(message.user_id));
        #     if (chatIndex !== -1) {
        #         console.log(`✅ Found private chat for user ID ${message.user_id}. Updating is_online to ${message.is_online}`);
        #         newPrivateChatsData[chatIndex].other_user.is_online = message.is_online;
        #         config.privateChatsData = newPrivateChatsData;
        #         console.log('📋 Updated privateChatsData:', config.privateChatsData);
        #         if (!window.isShowingContacts) {
        #             console.log('🎨 Rendering private chats due to status update');
        #             renderPrivateChats(newPrivateChatsData);
        #         } else {
        #             console.log('⏩ Skipped rendering private chats because isShowingContacts is true');
        #         }
        #     } else {
        #         console.warn(`⚠️ Private chat with user ID ${message.user_id} not found in privateChatsData`);
        #     }
        #
        #     // به‌روزرسانی هدر چت خصوصی
        #     const chatMessages = document.getElementById('chat-messages');
        #     const chatStatus = document.getElementById('chat-status');
        #     if (chatMessages.dataset.chatType === 'private' && chatMessages.dataset.chatId) {
        #         const chatData = config.privateChatsData.find(c => c.id == chatMessages.dataset.chatId);
        #         if (chatData && chatData.other_user.id === Number(message.user_id)) {
        #             console.log(`🎨 Updating chat header status for user ID ${message.user_id} to ${message.is_online ? 'Online' : 'Offline'}`);
        #             chatStatus.textContent = message.is_online ? 'Online' : 'Offline';
        #         } else {
        #             console.log(`⏩ Skipped updating chat header: No matching chat data for user ID ${message.user_id}`);
        #         }
        #     } else {
        #         console.log('⏩ Skipped updating chat header: Not in a private chat or no chatId');
        #     }
        # };
