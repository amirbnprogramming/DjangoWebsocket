# consumers.py
import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.core.exceptions import ValidationError
from django.utils import timezone

from custom_messages.models import Message
from groups.models import Group
from notifications.models import Notification
from notifications.notifications import delete_notification
from private_chats.models import PrivateChat
from users.models import CustomUser


# Configure logger for detailed debugging
logger = logging.getLogger(__name__)


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Establish WebSocket connection for user notifications."""
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        self.group_name = f'notifications_{self.user_id}'
        logger.info(f"Attempting WebSocket connection for user_id: {self.user_id}")

        if self.scope['user'].is_authenticated and str(self.scope['user'].id) == self.user_id:
            logger.info(f"User {self.scope['user'].username} authenticated for notifications WebSocket")
            # Add user to their own notification group
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            # Add user to their contacts' groups
            await self.add_to_contacts_groups()
            await self.accept()
            logger.info(f"WebSocket connection accepted for user_id: {self.user_id}, group: {self.group_name}")
        else:
            logger.warning(f"Unauthorized connection attempt for user_id: {self.user_id}")
            await self.close(code=4001)

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection and cleanup."""
        logger.info(f"WebSocket disconnected for user_id: {self.user_id}, close_code: {close_code}")
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
            # Remove user from contacts' groups
            await self.remove_from_contacts_groups()

    async def receive(self, text_data):
        """Process incoming WebSocket messages."""
        logger.info(f"Received message for user_id: {self.user_id}, data: {text_data}")
        try:
            data = json.loads(text_data)
            message_type = data.get('type')

            if message_type == 'delete_notification':
                notification_id = data.get('notification_id')
                if not notification_id:
                    logger.error(f"Missing notification_id in message for user_id: {self.user_id}")
                    return

                try:
                    user = await database_sync_to_async(CustomUser.objects.get)(id=self.user_id, is_active=True)
                    await database_sync_to_async(delete_notification)(user, notification_id)
                except CustomUser.DoesNotExist:
                    logger.error(f"User {self.user_id} does not exist or is inactive")
                except ValidationError as e:
                    logger.error(f"Validation error deleting notification {notification_id}: {str(e)}")
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON received for user_id: {self.user_id}: {text_data}")
        except Exception as e:
            logger.error(f"Error processing WebSocket message for user_id: {self.user_id}: {str(e)}")

    async def send_notification(self, event):
        """Send a notification to the WebSocket client."""
        payload = event['payload']
        logger.info(f"Sending notification to user_id: {self.user_id}, payload: {payload}")
        await self.send(text_data=json.dumps(payload))
        logger.info(f"Notification sent to user_id: {self.user_id}, notification_id: {payload['id']}")

    async def send_contact_update(self, event):
        """Send a contact update to the WebSocket client."""
        payload = event['payload']
        logger.info(f"Sending contact update to user_id: {self.user_id}, payload: {payload}")
        await self.send(text_data=json.dumps(payload))
        logger.info(f"Contact update sent to user_id: {self.user_id}, contact_id: {payload['contact_id']}")
        # Handle adding/removing contact in WebSocket groups
        if payload['action'] == 'add':
            await self.channel_layer.group_add(
                f"user_{payload['contact_id']}",
                self.channel_name
            )
        elif payload['action'] == 'remove':
            await self.channel_layer.group_discard(
                f"user_{payload['contact_id']}",
                self.channel_name
            )

    async def send_notification_delete(self, event):
        """Send a notification deletion to the WebSocket client."""
        payload = event['payload']
        logger.info(f"Sending notification delete to user_id: {self.user_id}, payload: {payload}")
        await self.send(text_data=json.dumps(payload))
        logger.info(f"Notification delete sent to user_id: {self.user_id}, notification_id: {payload['notification_id']}")

    async def user_status_update(self, event):
        """Send a user status update to the WebSocket client."""
        payload = event['payload']
        logger.info(f"Sending user status update to user_id: {self.user_id}, payload: {payload}")
        await self.send(text_data=json.dumps(payload))
        logger.info(f"User status update sent to user_id: {self.user_id}, user_id: {payload['user_id']}")

    @database_sync_to_async
    def get_contacts(self):
        """Retrieve the user's contacts from the database."""
        try:
            user = CustomUser.objects.get(id=self.user_id)
            return list(user.contacts.all())
        except CustomUser.DoesNotExist:
            return []

    async def add_to_contacts_groups(self):
        """Add the user to their contacts' WebSocket groups."""
        contacts = await self.get_contacts()
        for contact in contacts:
            await self.channel_layer.group_add(
                f"user_{contact.id}",
                self.channel_name
            )
            logger.info(f"Added user_id {self.user_id} to contact group user_{contact.id}")

    async def remove_from_contacts_groups(self):
        """Remove the user from their contacts' WebSocket groups."""
        contacts = await self.get_contacts()
        for contact in contacts:
            await self.channel_layer.group_discard(
                f"user_{contact.id}",
                self.channel_name
            )
            logger.info(f"Removed user_id {self.user_id} from contact group user_{contact.id}")


class GroupChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Establish WebSocket connection for group chats."""
        self.group_id = self.scope['url_route']['kwargs']['group_id']
        self.group_name = f'group_{self.group_id}'
        logger.info(f"Attempting WebSocket connection for group_id: {self.group_id}")

        # Check if the user is a member of the group
        if await self.is_group_member():
            logger.info(f"User {self.scope['user'].username} is a member of group_id: {self.group_id}")
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()
            logger.info(f"WebSocket connection accepted for group_id: {self.group_id}, group: {self.group_name}")
        else:
            logger.warning(f"User {self.scope['user'].username} is not a member of group_id: {self.group_id}")
            await self.close(code=4003)

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection and cleanup."""
        logger.info(f"WebSocket disconnected for group_id: {self.group_id}, close_code: {close_code}")
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        """Process incoming WebSocket messages for group chats."""
        logger.info(f"Received message for group_id: {self.group_id}, data: {text_data}")
        try:
            data = json.loads(text_data)
            if data['type'] == 'message':
                if not data.get('content'):
                    logger.error(f"Empty content received for group_id: {self.group_id}")
                    await self.send(text_data=json.dumps({'error': 'Message content cannot be empty'}))
                    return

                logger.info(
                    f"Processing new message for group_id: {self.group_id} from user: {self.scope['user'].username}")

                # Save the message to the database
                message = await self.save_message(data['content'], self.scope['user'], self.group_id)
                logger.info(f"Message saved, message_id: {message.id}, group_id: {self.group_id}")

                # Get the decrypted content for broadcasting
                decrypted_content = await self.get_message_content(message.id)
                if decrypted_content.startswith('[Encrypted content'):
                    logger.error(f"Failed to decrypt message {message.id} for group_id: {self.group_id}")
                    await self.send(text_data=json.dumps({'error': 'Failed to decrypt message'}))
                    return

                # Broadcast the message to the group
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        'type': 'send_message',
                        'content': decrypted_content,
                        'sender': {
                            'username': self.scope['user'].username,
                            'avatar': self.scope['user'].avatar.url if self.scope['user'].avatar else None,
                        },
                        'timestamp': message.timestamp.isoformat(),
                        'message_id': str(message.id),
                        'group_id': str(self.group_id)
                    }
                )
                logger.info(f"Message broadcasted to group: {self.group_name}")

                # Notify group members (except sender)
                await self.notify_group_members(message)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse message for group_id: {self.group_id}, error: {e}")
            await self.send(text_data=json.dumps({'error': 'Invalid message format'}))
        except Exception as e:
            logger.error(f"Error processing message for group_id: {self.group_id}, error: {e}")
            await self.send(text_data=json.dumps({'error': 'Server error'}))

    @database_sync_to_async
    def get_message_content(self, message_id):
        """Retrieve decrypted content of a message using the Message model."""
        try:
            message = Message.objects.get(id=message_id)
            return message.get_content()  # Use model's get_content for consistent decryption
        except Message.DoesNotExist:
            logger.error(f"Message {message_id} not found")
            return '[Message not found]'
        except Exception as e:
            logger.error(f"Error retrieving message {message_id}: {e}")
            return '[Encrypted content not available]'

    async def send_message(self, event):
        """Send a message to WebSocket clients in the group."""
        logger.info(f"Sending message to group_id: {self.group_id}, event: {event}")
        try:
            await self.send(text_data=json.dumps({
                'type': 'message',
                'content': event['content'],  # Use content from event to avoid double decryption
                'sender': event['sender'],
                'timestamp': event['timestamp'],
                'message_id': event['message_id'],
                'group_id': event['group_id']
            }))
            logger.info(f"Message sent to group_id: {self.group_id}, message_id: {event['message_id']}")
        except Exception as e:
            logger.error(
                f"Error sending message to group_id: {self.group_id}, message_id: {event['message_id']}, error: {e}")

    @database_sync_to_async
    def is_group_member(self):
        """Verify if the user is a member of the group."""
        logger.info(f"Checking if user {self.scope['user'].username} is a member of group_id: {self.group_id}")
        exists = Group.objects.filter(id=self.group_id, members=self.scope['user']).exists()
        logger.info(f"Membership check result for group_id: {self.group_id}: {exists}")
        return exists

    @database_sync_to_async
    def save_message(self, content, sender, group_id):
        """Save a group message to the database."""
        logger.info(f"Saving message for group_id: {group_id}, sender: {sender.username}")
        try:
            message = Message(
                sender=sender,
                content=content,
                group_id=group_id,
                message_type='TEXT',
                timestamp=timezone.now()
            )
            message.save()
            logger.info(f"Message saved successfully, message_id: {message.id}")
            return message
        except Exception as e:
            logger.error(f"Error saving message for group_id: {group_id}, error: {e}")
            raise

    @database_sync_to_async
    def notify_group_members(self, message):
        """Create and send notifications to group members (excluding the sender)."""
        logger.info(f"Creating notifications for group_id: {self.group_id}, message_id: {message.id}")
        try:
            recipients = message.group.members.exclude(id=message.sender.id)
            group = message.group

            for recipient in recipients:
                logger.info(f"Creating notification for user: {recipient.username}")
                notification = Notification.objects.create(
                    recipient=recipient,
                    notification_type='NEW_MESSAGE',
                    group=group,
                    message=message,
                    is_read=False
                )
                logger.info(f"Notification created for user: {recipient.username}, notification_id: {notification.id}")
                self.channel_layer.group_send(
                    f'notifications_{recipient.id}',
                    {
                        'type': 'send_notification',
                        'notification_id': str(notification.id),
                        'content': f"New message from @{self.scope['user'].username} in {group.name}",
                        'message_id': str(message.id),
                        'sender_username': self.scope['user'].username,
                        'timestamp': message.timestamp.isoformat(),
                        'notification_type': notification.notification_type
                    }
                )
                logger.info(f"Notification sent to user: {recipient.username}, group: notifications_{recipient.id}")
        except Exception as e:
            logger.error(f"Error notifying group members for message {message.id}: {e}")


class PrivateChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Establish WebSocket connection for private chats."""
        self.chat_id = self.scope['url_route']['kwargs']['chat_id']
        self.group_name = f'private_chat_{self.chat_id}'
        logger.info(f"Attempting WebSocket connection for chat_id: {self.chat_id}")

        # Check if the user is part of the private chat
        if await self.is_chat_member():
            logger.info(f"User {self.scope['user'].username} is a member of chat_id: {self.chat_id}")
            await self.channel_layer.group_add(self.group_name, self.channel_name)
            await self.accept()
            logger.info(f"WebSocket connection accepted for chat_id: {self.chat_id}, group: {self.group_name}")
        else:
            logger.warning(f"User {self.scope['user'].username} is not a member of chat_id: {self.chat_id}")
            await self.close(code=4003)

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection and cleanup."""
        logger.info(f"WebSocket disconnected for chat_id: {self.chat_id}, close_code: {close_code}")
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        """Process incoming WebSocket messages for private chats."""
        logger.info(f"Received message for chat_id: {self.chat_id}, data: {text_data}")
        try:
            data = json.loads(text_data)
            if data['type'] == 'message':
                if not data.get('content'):
                    logger.error(f"Empty content received for chat_id: {self.chat_id}")
                    await self.send(text_data=json.dumps({'error': 'Message content cannot be empty'}))
                    return

                logger.info(
                    f"Processing new message for chat_id: {self.chat_id} from user: {self.scope['user'].username}")

                # Save the message to the database
                message = await self.save_message(data['content'], self.scope['user'], self.chat_id)
                logger.info(f"Message saved, message_id: {message.id}, chat_id: {self.chat_id}")

                # Get the decrypted content for broadcasting
                decrypted_content = await self.get_message_content(message.id)
                logger.info(f"Decrypted message content: {decrypted_content}")
                if decrypted_content.startswith('[Encrypted content'):
                    logger.error(f"Failed to decrypt message {message.id} for chat_id: {self.chat_id}")
                    await self.send(text_data=json.dumps({'error': 'Failed to decrypt message'}))
                    return

                # Broadcast the message to the chat
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        'type': 'send_message',
                        'content': decrypted_content,
                        'sender': {
                            'username': self.scope['user'].username,
                            'avatar': self.scope['user'].avatar.url if self.scope['user'].avatar else None,
                        },
                        'timestamp': message.timestamp.isoformat(),
                        'message_id': str(message.id),
                        'chat_id': str(self.chat_id)
                    }
                )
                logger.info(f"Message broadcasted to chat: {self.group_name}")

                # Notify the other user
                await self.notify_other_user(message)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse message for chat_id: {self.chat_id}, error: {e}")
            await self.send(text_data=json.dumps({'error': 'Invalid message format'}))
        except Exception as e:
            logger.error(f"Error processing message for chat_id: {self.chat_id}, error: {e}")
            await self.send(text_data=json.dumps({'error': 'Server error'}))

    @database_sync_to_async
    def save_message(self, content, sender, chat_id):
        """Save a private chat message to the database."""
        logger.info(f"Saving message for chat_id: {chat_id}, sender: {sender.username}, content: {content}")
        try:
            message = Message(
                sender=sender,
                content=content,
                private_chat_id=chat_id,
                message_type='TEXT',
                timestamp=timezone.now()
            )
            message.save()
            logger.info(f"Message saved successfully, message_id: {message.id}")
            return message
        except Exception as e:
            logger.error(f"Error saving message for chat_id: {chat_id}, error: {e}")
            raise

    async def send_message(self, event):
        """Send a message to WebSocket clients in the private chat."""
        logger.info(f"Sending message to chat_id: {self.chat_id}, event: {event}")
        try:
            await self.send(text_data=json.dumps({
                'type': 'message',
                'content': event['content'],
                'sender': event['sender'],
                'timestamp': event['timestamp'],
                'message_id': event['message_id'],
                'chat_id': event['chat_id']
            }))
            logger.info(f"Message sent to chat_id: {self.chat_id}, message_id: {event['message_id']}")
        except Exception as e:
            logger.error(
                f"Error sending message to chat_id: {self.chat_id}, message_id: {event['message_id']}, error: {e}")

    @database_sync_to_async
    def get_message_content(self, message_id):
        """Retrieve decrypted content of a message using the Message model."""
        try:
            message = Message.objects.get(id=message_id)
            return message.get_content()  # Use model's get_content for consistent decryption
        except Message.DoesNotExist:
            logger.error(f"Message {message_id} not found")
            return '[Message not found]'
        except Exception as e:
            logger.error(f"Error retrieving message {message_id}: {e}")
            return '[Encrypted content not available]'

    @database_sync_to_async
    def is_chat_member(self):
        """Verify if the user is part of the private chat."""
        logger.info(f"Checking if user {self.scope['user'].username} is a member of chat_id: {self.chat_id}")
        exists = PrivateChat.objects.filter(id=self.chat_id, user_1=self.scope['user']).exists() or \
                 PrivateChat.objects.filter(id=self.chat_id, user_2=self.scope['user']).exists()
        logger.info(f"Membership check result for chat_id: {self.chat_id}: {exists}")
        return exists

    @database_sync_to_async
    def notify_other_user(self, message):
        """Create and send a notification to the other user in the private chat."""
        logger.info(f"Creating notification for chat_id: {self.chat_id}, message_id: {message.id}")
        try:
            chat = message.private_chat
            other_user = chat.user_1 if chat.user_2 == message.sender else chat.user_2

            if other_user != self.scope['user']:
                logger.info(f"Creating notification for user: {other_user.username}")
                notification = Notification.objects.create(
                    recipient=other_user,
                    notification_type='NEW_MESSAGE',
                    private_chat=chat,
                    message=message,
                    is_read=False
                )
                logger.info(f"Notification created for user: {other_user.username}, notification_id: {notification.id}")
                self.channel_layer.group_send(
                    f'notifications_{other_user.id}',
                    {
                        'type': 'send_notification',
                        'notification_id': str(notification.id),
                        'message_id': str(message.id),
                        'sender_username': self.scope['user'].username,
                        'timestamp': message.timestamp.isoformat(),
                        'notification_type': notification.notification_type
                    }
                )
                logger.info(f"Notification sent to user: {other_user.username}, group: notifications_{other_user.id}")
        except Exception as e:
            logger.error(f"Error notifying user for message {message.id}: {e}")


class OnlineStatusConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """Establish WebSocket connection for tracking user online status."""
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        self.user = await self.get_user(self.user_id)

        if not self.user:
            logger.warning(f"User {self.user_id} does not exist")
            await self.close(code=4001)  # Specific error code for non-existent user
            return

        # Add user to their own group
        self.group_name = f"user_{self.user_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        logger.info(f"OnlineStatus WebSocket connected for user_id: {self.user_id}")

        # Set user online status
        await self.set_user_online(True)

        # Notify contacts of the status change
        await self.notify_contacts_status(True)

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection and update user status."""
        if hasattr(self, 'user') and self.user:
            logger.info(f"OnlineStatus WebSocket disconnecting for user_id: {self.user_id}, close_code: {close_code}")
            # Set user offline status
            await self.set_user_online(False)
            # Notify contacts of the status change
            await self.notify_contacts_status(False)
            # Remove user from their group
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
            logger.info(f"OnlineStatus WebSocket disconnected for user_id: {self.user_id}, close_code: {close_code}")
        else:
            logger.warning(f"Disconnect called but no user associated for user_id: {self.user_id}")

    @database_sync_to_async
    def get_user(self, user_id):
        """Retrieve user from the database by user_id."""
        try:
            return CustomUser.objects.get(id=user_id)
        except CustomUser.DoesNotExist:
            logger.error(f"User with id {user_id} does not exist")
            return None

    @database_sync_to_async
    def set_user_online(self, is_online):
        """Update the user's online status in the database."""
        try:
            self.user.is_online = is_online
            self.user.save(update_fields=['is_online'])
            logger.info(f"User {self.user_id} set to is_online={is_online}")
        except Exception as e:
            logger.error(f"Error setting is_online={is_online} for user {self.user_id}: {str(e)}")

    @database_sync_to_async
    def get_contacts(self):
        """Retrieve the user's contacts from the database."""
        try:
            contacts = list(self.user.contacts.all())
            logger.info(
                f"Retrieved {len(contacts)} contacts for user {self.user_id}: {[contact.id for contact in contacts]}")
            return contacts
        except Exception as e:
            logger.error(f"Error retrieving contacts for user {self.user_id}: {str(e)}")
            return []

    async def notify_contacts_status(self, is_online):
        """Notify the user's contacts of their online/offline status."""
        try:
            contacts = await self.get_contacts()
            if not contacts:
                logger.warning(f"No contacts found for user {self.user_id}")
                return

            for contact in contacts:
                group_name = f"user_{contact.id}"
                payload = {
                    'type': 'user_status_update',
                    'user_id': int(self.user_id),
                    'is_online': is_online,
                    'username': self.user.username,
                }
                await self.channel_layer.group_send(
                    group_name,
                    {
                        'type': 'user_status_update',
                        'payload': payload
                    }
                )
                logger.info(
                    f"Notified contact {contact.id} of user {self.user_id} status: is_online={is_online}, group: {group_name}")
        except Exception as e:
            logger.error(f"Error notifying contacts for user {self.user_id}: {str(e)}")

    async def user_status_update(self, event):
        """Send user status update to the WebSocket client."""
        try:
            payload = event['payload']
            logger.debug(f"Sending user_status_update to client: {payload}")
            await self.send(text_data=json.dumps(payload))
        except Exception as e:
            logger.error(f"Error sending user_status_update for user {self.user_id}: {str(e)}")