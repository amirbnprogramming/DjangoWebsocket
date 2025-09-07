from rest_framework import serializers

from users.models import CustomUser
from websocketChatProject import settings


# Contacts
class ContactSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'username', 'full_name', 'avatar_url', 'is_online']

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_avatar_url(self, obj):
        # check if avatar file is valid?
        if obj.avatar and hasattr(obj.avatar, 'url'):
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.avatar.url)
            return obj.avatar.url

        # use default
        request = self.context.get('request')
        print('Default:',request.build_absolute_uri(settings.DEFAULT_USER_AVATAR))
        return request.build_absolute_uri(settings.DEFAULT_USER_AVATAR) if request else settings.DEFAULT_USER_AVATAR