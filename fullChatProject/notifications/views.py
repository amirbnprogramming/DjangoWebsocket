from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from chatroom.views import PermissionsCustom
from groups.models import Group
from notifications.models import Notification
from notifications.serializers import NotificationSerializer
from private_chats.models import PrivateChat


class NotificationView(PermissionsCustom):
    def get(self, request):
        """
        Retrieve notification details or list of notifications for the authenticated user:
        - notification_id: Details of a specific notification (unread, with optional time_range: 1m, 1h, 1d).
        - group_id or private_chat_id: List unread notifications in a specific group or private chat.
        - No query params: List all unread notifications for the authenticated user.
        """
        user = request.user
        queryset = Notification.objects.filter(recipient=user, is_read=False).select_related('recipient', 'message',
                                                                                             'group', 'private_chat')
        notification_id = request.query_params.get('notification_id')
        group_id = request.query_params.get('group_id')
        private_chat_id = request.query_params.get('private_chat_id')
        time_range = request.query_params.get('time_range')

        if notification_id:
            # Retrieve a specific notification
            notification = get_object_or_404(Notification, id=notification_id, is_read=False, recipient=user)
            # Apply time range filter if provided
            if time_range:
                try:
                    if time_range == '1m':
                        time_threshold = timezone.now() - timedelta(minutes=1)
                    elif time_range == '1h':
                        time_threshold = timezone.now() - timedelta(hours=1)
                    elif time_range == '1d':
                        time_threshold = timezone.now() - timedelta(days=1)
                    else:
                        return Response({"error": "Invalid time_range format. Use '1m', '1h', or '1d'"},
                                        status=status.HTTP_400_BAD_REQUEST)
                    if notification.created_at < time_threshold:
                        return Response({"error": f"Notification is older than {time_range}"},
                                        status=status.HTTP_400_BAD_REQUEST)
                except ValueError:
                    return Response({"error": "Invalid time_range value"}, status=status.HTTP_400_BAD_REQUEST)
            serializer = NotificationSerializer(notification)
            return Response(serializer.data, status=status.HTTP_200_OK)

        if group_id:
            # List notifications in a group
            group = get_object_or_404(Group, id=group_id, is_active=True)
            if user not in group.members.all() and user != group.owner:
                return Response({"error": "You are not a member of this group"}, status=status.HTTP_403_FORBIDDEN)
            queryset = queryset.filter(group=group)
        elif private_chat_id:
            # List notifications in a private chat
            private_chat = get_object_or_404(PrivateChat, id=private_chat_id, is_active=True)
            if user != private_chat.user_1 and user != private_chat.user_2:
                return Response({"error": "You are not a member of this private chat"},
                                status=status.HTTP_403_FORBIDDEN)
            queryset = queryset.filter(private_chat=private_chat)
        else:
            # List all unread notifications for the user
            queryset = queryset  # No additional filtering needed, already filtered by recipient=user and is_read=False

        # Apply time range filter if provided
        if time_range:
            try:
                if time_range == '1m':
                    time_threshold = timezone.now() - timedelta(minutes=1)
                elif time_range == '1h':
                    time_threshold = timezone.now() - timedelta(hours=1)
                elif time_range == '1d':
                    time_threshold = timezone.now() - timedelta(days=1)
                else:
                    return Response({"error": "Invalid time_range format. Use '1m', '1h', or '1d'"},
                                    status=status.HTTP_400_BAD_REQUEST)
                queryset = queryset.filter(created_at__gte=time_threshold)
            except ValueError:
                return Response({"error": "Invalid time_range value"}, status=status.HTTP_400_BAD_REQUEST)

        # Order by created_at (newest first)
        queryset = queryset.order_by('-created_at')
        serializer = NotificationSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        """
        Create a new notification in a group or private chat (staff only).
        - Body: {'recipient_id': uuid, 'notification_type': string, 'group_id': uuid, 'private_chat_id': uuid, 'message_id': uuid}
        - Either group_id or private_chat_id can be provided, not both.
        """
        user = request.user
        if not user.is_staff:
            return Response({"error": "Only staff can create notifications"}, status=status.HTTP_403_FORBIDDEN)

        serializer = NotificationSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            group_id = request.data.get('group_id')
            private_chat_id = request.data.get('private_chat_id')
            # Validate that exactly one of group_id or private_chat_id is provided (if any)
            if bool(group_id) == bool(private_chat_id) and group_id and private_chat_id:
                return Response({"error": "Provide at most one of group_id or private_chat_id"},
                                status=status.HTTP_400_BAD_REQUEST)
            # Validate group or private chat access
            if group_id:
                get_object_or_404(Group, id=group_id, is_active=True)
            if private_chat_id:
                get_object_or_404(PrivateChat, id=private_chat_id, is_active=True)
            notification = serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """
        Soft delete a specific notification (mark as read).
        - Body: {'notification_id': uuid}
        - Only the recipient or staff can delete.
        """
        user = request.user
        notification_id = request.data.get('notification_id')
        if not notification_id:
            return Response({"error": "notification_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        notification = get_object_or_404(Notification, id=notification_id, is_read=False)
        if notification.recipient != user and not user.is_staff:
            return Response({"error": "You can only delete your own notifications or must be staff"},
                            status=status.HTTP_403_FORBIDDEN)

        notification.delete()
        return Response({"success": f"Notification {notification_id} marked as read"}, status=status.HTTP_200_OK)