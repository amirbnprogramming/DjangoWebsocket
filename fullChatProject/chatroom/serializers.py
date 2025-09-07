from rest_framework import serializers
from rest_framework.serializers import SerializerMethodField

from websocketChatProject import settings
from users.models import CustomUser

# Define static URL for the message sound file
MESSAGE_SOUND_URL = '/static/sounds/new_message.mp3'
ANIMATION_TYPE = 'fade_in_slide'  # Default animation type


class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='get_full_name', read_only=True)
    avatar = SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'username', 'email', 'full_name', 'avatar', 'is_online', 'date_joined']

    def get_avatar(self, obj):
        request = self.context.get('request')
        if obj.avatar and hasattr(obj.avatar, 'url'):
            return request.build_absolute_uri(obj.avatar.url)
        return request.build_absolute_uri(settings.DEFAULT_USER_AVATAR)


