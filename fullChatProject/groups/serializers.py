import logging

from attr import attrs
from rest_framework import serializers

from contacts.serializers import ContactSerializer
from custom_messages.models import Message
from custom_messages.serializers import MessageSerializer
from groups.models import Group
from websocketChatProject import settings
logger = logging.getLogger(__name__)


class GroupSerializer(serializers.ModelSerializer):
    owner = serializers.StringRelatedField(read_only=True)  # Display owner's username
    members = ContactSerializer(many=True, read_only=True)  # Use ContactSerializer for members
    avatar_url = serializers.SerializerMethodField()
    total_members = serializers.IntegerField(read_only=True)
    last_message = serializers.SerializerMethodField()
    avatar = serializers.ImageField(write_only=True, required=False)


    class Meta:
        model = Group
        fields = ['id', 'name', 'owner', 'members', 'avatar', 'avatar_url', 'created_at', 'updated_at', 'is_active',
                  'total_members', 'last_message']
        read_only_fields = ['id', 'owner', 'members', 'created_at', 'updated_at', 'is_active']

    def get_avatar_url(self, obj):
        # check if avatar file is valid?
        if obj.avatar and hasattr(obj.avatar, 'url'):
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
            return obj.avatar.url

        # use default
        request = self.context.get('request')
        return request.build_absolute_uri(settings.DEFAULT_GROUP_AVATAR) if request else settings.DEFAULT_GROUP_AVATAR


    def create(self, validated_data):
        logger.info(f"Validated data in serializer: {validated_data}")

        avatar_file = validated_data.pop('avatar', None)
        group = Group.objects.create(**validated_data)

        if avatar_file:
            group.avatar = avatar_file
            group.save()

        return group

    def update(self, instance, validated_data):
        avatar_file = validated_data.pop('avatar', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if avatar_file:
            instance.avatar = avatar_file

        instance.save()
        return instance

    def get_last_message(self, obj):
        message = Message.objects.filter(group=obj, is_active=True).order_by('-timestamp').first()
        if message:
            message_serializer_data = MessageSerializer(message).data
            print('dooodooool',message_serializer_data['content'])
            last_message = {
                'content': message_serializer_data['content'],
                'timestamp': message_serializer_data['timestamp'],
                'sender': message_serializer_data['sender'],
            }
            return last_message
        return None

