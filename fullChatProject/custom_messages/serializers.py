from django.contrib.auth import get_user_model
from rest_framework import serializers

from custom_messages.models import Message
from users.serializers import CustomUserSerializer

CustomUser = get_user_model()

class MessageSerializer(serializers.ModelSerializer):
    sender = CustomUserSerializer(read_only=True)
    group = serializers.StringRelatedField(allow_null=True, read_only=True)  # Display group name if exists
    private_chat = serializers.StringRelatedField(allow_null=True, read_only=True)  # Display private chat details if exists
    content = serializers.CharField()  # For input (raw content before encryption)
    group_id = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    private_chat_id = serializers.UUIDField(write_only=True, required=False,allow_null=True)  # فیلد ورودی برای private_chat_id

    class Meta:
        model = Message
        fields = ['id', 'sender', 'group', 'private_chat', 'content', 'message_type', 'timestamp', 'updated_at',
                  'group_id', 'private_chat_id']
        read_only_fields = ['id', 'sender', 'timestamp', 'updated_at', 'group', 'private_chat']


    def validate(self, data):
        print('start validate')
        group_id = data.get('group_id')
        private_chat_id = data.get('private_chat_id')
        print(f"Validating: group_id={group_id}, private_chat_id={private_chat_id}")  # Debugging

        if self.context['request'].method == 'POST':
            if bool(group_id) == bool(private_chat_id):
                raise serializers.ValidationError("Provide exactly one of group_id or private_chat_id")
        return data


    def create(self, validated_data):
        print('start create')  # Debugging
        # Set sender from request user
        validated_data['sender'] = self.context['request'].user
        # Encrypt content before saving
        raw_content = validated_data.pop('content')
        message = Message(**validated_data)
        message.set_content(raw_content)
        message.save()
        return message

    def update(self, instance, validated_data):
        print('start update')  # Debugging
        # Update content and message_type if provided
        if 'content' in validated_data:
            raw_content = validated_data.pop('content')
            instance.set_content(raw_content)
        if 'message_type' in validated_data:
            instance.message_type = validated_data.pop('message_type')
        return super().update(instance, validated_data)

    def to_representation(self, instance):
        print('start to_representation')
        # Decrypt content for output
        representation = super().to_representation(instance)
        representation['content'] = instance.get_content()
        return representation




