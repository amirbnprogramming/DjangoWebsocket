from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import serializers

from notifications.models import Notification
from groups.models import Group
from private_chats.models import PrivateChat
from custom_messages.models import Message

CustomUser = get_user_model()


class NotificationSerializer(serializers.ModelSerializer):
    recipient = serializers.StringRelatedField(read_only=True)  # Display username of recipient
    group = serializers.StringRelatedField(allow_null=True, read_only=True)  # Display group name if exists
    private_chat = serializers.StringRelatedField(allow_null=True, read_only=True)  # Display private chat details if exists

    recipient_id = serializers.IntegerField(write_only=True)  # For creating notification
    group_id = serializers.UUIDField(required=False, allow_null=True)
    private_chat_id = serializers.UUIDField(required=False, allow_null=True)

    message_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    message = serializers.SerializerMethodField(read_only=True)


    class Meta:
        model = Notification
        fields = ['id', 'recipient', 'notification_type', 'group', 'private_chat', 'message', 'created_at',
                  'is_read','recipient_id', 'group_id', 'private_chat_id', 'message_id']


    def get_message(self, obj):
        if obj.message:
            message = {
                'id': obj.message.id,
                'sender': {
                    'id': obj.message.sender.id,
                    'username': obj.message.sender.username,
                    'avatar': obj.message.sender.avatar.url
                } if obj.message.sender else None,
                'timestamp': obj.message.timestamp,
                'content': obj.message.get_content()
            }
            return message
        return None

    def validate(self, data):
        notification_type = data.get('notification_type')
        if notification_type not in dict(Notification.NOTIFICATION_TYPES):
            raise serializers.ValidationError(
                f"Invalid notification_type. Choose from {list(dict(Notification.NOTIFICATION_TYPES).keys())}")
        return data

    def create(self, validated_data):
        # Map write-only fields to model fields
        validated_data['recipient'] = get_object_or_404(CustomUser, id=validated_data.pop('recipient_id'))
        if validated_data.get('group_id'):
            validated_data['group'] = get_object_or_404(Group, id=validated_data.pop('group_id'))
        if validated_data.get('private_chat_id'):
            validated_data['private_chat'] = get_object_or_404(PrivateChat, id=validated_data.pop('private_chat_id'))
        if validated_data.get('message_id'):
            validated_data['message'] = get_object_or_404(Message, id=validated_data.pop('message_id'))
        return Notification.objects.create(**validated_data)
