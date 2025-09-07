import logging

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from chatroom.views import PermissionsCustom
from custom_messages.models import Message
from custom_messages.serializers import MessageSerializer
from groups.models import Group
from private_chats.models import PrivateChat

logger = logging.getLogger(__name__)

class MessageView(PermissionsCustom):

    def get(self, request):
        """
        Retrieve message details or list of messages for the authenticated user:
        - message_id: Details of a specific message (if user is a member of group/chat).
        - group_id or private_chat_id: List messages in a specific group or private chat.
        """
        user = request.user
        queryset = Message.objects.filter(is_active=True).select_related('sender').prefetch_related('group', 'private_chat')
        message_id = request.query_params.get('message_id')
        group_id = request.query_params.get('group_id')
        private_chat_id = request.query_params.get('private_chat_id')

        if message_id:
            # Retrieve a specific message
            message = get_object_or_404(Message, id=message_id, is_active=True)
            if message.group and (user not in message.group.members.all() and user != message.group.owner):
                return Response({"error": "You are not a member of this group"}, status=status.HTTP_403_FORBIDDEN)
            if message.private_chat and (user != message.private_chat.user_1 and user != message.private_chat.user_2):
                return Response({"error": "You are not a member of this private chat"}, status=status.HTTP_403_FORBIDDEN)
            serializer = MessageSerializer(message)
            return Response(serializer.data, status=status.HTTP_200_OK)

        if group_id:
            # List messages in a group
            group = get_object_or_404(Group, id=group_id, is_active=True)
            if user not in group.members.all() and user != group.owner:
                return Response({"error": "You are not a member of this group"}, status=status.HTTP_403_FORBIDDEN)
            queryset = queryset.filter(group=group)
        elif private_chat_id:
            # List messages in a private chat
            private_chat = get_object_or_404(PrivateChat, id=private_chat_id, is_active=True)
            if user != private_chat.user_1 and user != private_chat.user_2:
                return Response({"error": "You are not a member of this private chat"}, status=status.HTTP_403_FORBIDDEN)
            queryset = queryset.filter(private_chat=private_chat)
        else:
            return Response({"error": "Either group_id, private_chat_id, or message_id is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        # Order by timestamp (newest first)
        queryset = queryset.order_by('-timestamp')
        serializer = MessageSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        """
        Create a new message in a group or private chat.
        - Body: {'group_id': uuid, 'private_chat_id': uuid, 'content': string, 'message_type': string}
        - Either group_id or private_chat_id must be provided, not both.
        """

        user = request.user
        logger.warning(f"Request user: {request.user}, Is authenticated: {request.user.is_authenticated}")
        logger.warning(f"Raw request body: {request.body}")
        try:
            serializer = MessageSerializer(data=request.data, context={'request': request})
            logger.warning("Serializer is started to creating and validating data")
        except Exception as e:
            logger.error(f"Serializer initialization failed: {str(e)}")
            raise

        logger.warning("Serializer is started to creating and validating data")

        if serializer.is_valid():
            group_id = request.data.get('group_id')
            private_chat_id = request.data.get('private_chat_id')

            # Validate that exactly one of group_id or private_chat_id is provided
            if bool(group_id) == bool(private_chat_id):
                return Response({"error": "Provide exactly one of group_id or private_chat_id"},
                                status=status.HTTP_400_BAD_REQUEST)

            # Check access permissions
            if group_id:
                group = get_object_or_404(Group, id=group_id, is_active=True)
                if user not in group.members.all() and user != group.owner:
                    return Response({"error": "You are not a member of this group"}, status=status.HTTP_403_FORBIDDEN)
            elif private_chat_id:
                private_chat = get_object_or_404(PrivateChat, id=private_chat_id, is_active=True)
                if user != private_chat.user_1 and user != private_chat.user_2:
                    return Response({"error": "You are not a member of this private chat"}, status=status.HTTP_403_FORBIDDEN)

            message = serializer.save(sender=user)
            # notify_new_message(message)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        """
        Update a specific message (content and message_type).
        - Body: {'message_id': uuid, 'content': string, 'message_type': string}
        - Only the sender or staff can update.
        """
        user = request.user
        message_id = request.data.get('message_id')
        if not message_id:
            return Response({"error": "message_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        message = get_object_or_404(Message, id=message_id, is_active=True)
        if message.sender != user and not user.is_staff:
            return Response({"error": "You can only update your own messages or must be staff"},
                            status=status.HTTP_403_FORBIDDEN)

        serializer = MessageSerializer(message, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """
        Soft delete a specific message.
        - Body: {'message_id': uuid}
        - Only the sender or staff can delete.
        """
        user = request.user
        message_id = request.data.get('message_id')
        if not message_id:
            return Response({"error": "message_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        message = get_object_or_404(Message, id=message_id, is_active=True)
        if message.sender != user and not user.is_staff:
            return Response({"error": "You can only delete your own messages or must be staff"},
                            status=status.HTTP_403_FORBIDDEN)

        message.delete()
        return Response({"success": f"Message {message_id} deleted"}, status=status.HTTP_200_OK)



