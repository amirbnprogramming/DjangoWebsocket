from rest_framework import serializers
from django.db.models import Max

from custom_messages.models import Message
from custom_messages.serializers import MessageSerializer
from .models import PrivateChat

class PrivateChatSerializer(serializers.ModelSerializer):
    other_user = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = PrivateChat
        fields = ['id', 'other_user', 'created_at', 'updated_at', 'is_active', 'last_message']
        read_only_fields = ['id']

    def create(self, validated_data):
        # Extract user_1 and user_2 from context
        user_1 = self.context.get('request').user if self.context.get('request') else self.context.get('user')
        user_2 = self.context['target_user']
        if not user_1:
            raise serializers.ValidationError("User must be provided in context")
        return PrivateChat.objects.create(user_1=user_1, user_2=user_2)

    def get_other_user(self, obj):
        # Get user from context (either from request or directly passed user)
        user = self.context.get('request').user if self.context.get('request') else self.context.get('user')
        if not user:
            raise serializers.ValidationError("User must be provided in context")
        other_user = obj.user_2 if obj.user_1 == user else obj.user_1
        return {
            'username': other_user.username,
            'avatar_url': self._get_avatar_url(other_user),
            'is_online': other_user.is_online,
            'id': other_user.id,
        }

    def _get_avatar_url(self, user):
        request = self.context.get('request')
        if user.avatar and hasattr(user.avatar, 'url'):
            return request.build_absolute_uri(user.avatar.url)
        return ''

    def get_last_message(self, obj):
        message = Message.objects.filter(private_chat=obj, is_active=True).order_by('-timestamp').first()
        if message:
            message_serializer_data = MessageSerializer(message).data
            last_message = {
                'content': message_serializer_data['content'],
                'timestamp': message_serializer_data['timestamp'],
                'sender': message_serializer_data['sender'],
            }
            return last_message
        return None