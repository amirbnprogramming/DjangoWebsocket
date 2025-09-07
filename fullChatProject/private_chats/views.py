from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from Utils import notify_private_chat_action
from chatroom.views import PermissionsCustom
from private_chats.models import PrivateChat
from private_chats.serializers import PrivateChatSerializer
from users.models import CustomUser


class PrivateChatView(PermissionsCustom):

    def get(self, request):
        """
        Retrieve private chat details or list of private chats for the authenticated user:
        - chat_id: Details of a specific private chat (if user is a member) : api/private-chats?chat_id=8e38539d-7999-4701-badd-4f728ccb3b1b
        - No query params: List all private chats where user is a member : api/private-chats/
        """
        user = request.user
        chat_id = request.query_params.get('chat_id')

        if chat_id:
            # Retrieve a specific private chat
            chat = get_object_or_404(PrivateChat, id=chat_id, is_active=True)
            if user != chat.user_1 and user != chat.user_2:
                return Response({"error": "You are not a member of this private chat"},
                                status=status.HTTP_403_FORBIDDEN)
            serializer = PrivateChatSerializer(chat, context={'request': request, 'user': user})
            return Response(serializer.data, status=status.HTTP_200_OK)

        # List all private chats where user is a member
        chats = PrivateChat.objects.filter(Q(user_1=user) | Q(user_2=user), is_active=True).select_related('user_1', 'user_2').order_by('-created_at')
        for chat in chats:
            print(chat.user_1, chat.user_2)
        serializer = PrivateChatSerializer(chats, many=True, context={'request': request, 'user': user})
        print(serializer.data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        """
        Create a new private chat for the authenticated user.
        - Body: {'user_id': uuid-of-contact}
        - The target user must be in the authenticated user's contacts.
        """
        user = request.user
        other_user_username = request.data.get('other_user')

        if not other_user_username:
            return Response({"error": "other_user is required"}, status=status.HTTP_400_BAD_REQUEST)

        target_user = get_object_or_404(CustomUser, username=other_user_username, is_active=True)
        if target_user == user:
            return Response({"error": "You cannot create a private chat with yourself"},
                            status=status.HTTP_400_BAD_REQUEST)

        if target_user.is_staff:
            return Response({"error": "You cannot create a private chat with this users"},
                            status=status.HTTP_400_BAD_REQUEST)

        if target_user not in user.contacts.all():
            return Response({"error": f"User {target_user.username} is not in your contacts"},
                            status=status.HTTP_400_BAD_REQUEST)

        # Check if a chat already exists between these users
        existing_chat = PrivateChat.objects.filter(
            Q(user_1=user, user_2=target_user) | Q(user_1=target_user, user_2=user),
            is_active=True
        ).first()
        if existing_chat:
            return Response({"error": f"A private chat already exists with {target_user.username}"},
                            status=status.HTTP_400_BAD_REQUEST)

        serializer = PrivateChatSerializer(data={}, context={'request': request, 'target_user': target_user})
        if serializer.is_valid():
            chat = serializer.save(user_1=user, user_2=target_user)
            notify_private_chat_action(chat, 'PRIVATE_CHAT_CREATE')
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """
        Soft delete a specific private chat.
        - Body: {'chat_id': uuid}
        - Only members of the chat can delete it.
        """
        user = request.user
        chat_id = request.data.get('chat_id')
        if not chat_id:
            return Response({"error": "chat_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        chat = get_object_or_404(PrivateChat, id=chat_id, is_active=True)
        if user != chat.user_1 and user != chat.user_2:
            return Response({"error": "You are not a member of this private chat"}, status=status.HTTP_403_FORBIDDEN)

        notify_private_chat_action(chat, 'PRIVATE_CHAT_REMOVE')
        chat.delete()
        return Response({"success": f"Private chat with {chat.user_1.username} and {chat.user_2.username} deleted"},
                        status=status.HTTP_200_OK)

