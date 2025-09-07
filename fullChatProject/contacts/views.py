import logging

from django.db import transaction,models
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from Utils import notify_private_chat_action
from notifications.notifications import notify_contact_action

from chatroom.views import PermissionsCustom
from contacts.serializers import ContactSerializer
from private_chats.models import PrivateChat
from users.models import CustomUser

logger = logging.getLogger(__name__)


class ContactsView(PermissionsCustom):

    def get(self, request):
        """
        Retrieve contacts or a specific contact for the authenticated user:
        - No query params: List all contacts of the user : api/contacts
        - contact_id: Details of a specific contact : api/contacts?contact_id=4
        """
        user = request.user
        contact_id = request.query_params.get('contact_id')
        if contact_id:
            # Retrieve a specific contact
            contact = get_object_or_404(CustomUser, id=contact_id, is_active=True, is_staff=False, is_superuser=False)
            if contact not in user.contacts.all():
                return Response({"error": "This user is not in your contacts"}, status=status.HTTP_403_FORBIDDEN)
            serializer = ContactSerializer(contact)
            return Response(serializer.data, status=status.HTTP_200_OK)

        # List all contacts
        contacts = user.contacts.filter(is_active=True).order_by('username')
        serializer = ContactSerializer(contacts, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        """
        Add a new contact to the authenticated user's contact list.
        - Body: {'user_id': uuid-of-user}
        """
        user = request.user
        user_id = request.data.get('user_id')
        if not user_id:
            return Response({"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        contact_to_add = get_object_or_404(CustomUser, id=user_id, is_active=True)

        if contact_to_add == user:
            return Response({"error": "You cannot add yourself as a contact"}, status=status.HTTP_400_BAD_REQUEST)

        if contact_to_add.is_staff:
            return Response({"error": "You cannot add this user as a contact"}, status=status.HTTP_400_BAD_REQUEST)

        if contact_to_add in user.contacts.all():
            return Response({"error": f"User {contact_to_add.username} is already in your contacts"},
                            status=status.HTTP_400_BAD_REQUEST)

        user.contacts.add(contact_to_add)
        notify_contact_action(user, contact_to_add,'CONTACT_ADD')

        return Response({"success": f"User {contact_to_add.username} added to your contacts"},
                        status=status.HTTP_201_CREATED)

    def delete(self, request):
        """
        Remove a specific contact from the authenticated user's contact list.
        - Body: {'contact_id': uuid-of-user}
        """
        user = request.user
        contact_id = request.data.get('contact_id')
        if not contact_id:
            return Response({"error": "contact_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        contact_to_remove = get_object_or_404(CustomUser, id=contact_id, is_active=True)
        if contact_to_remove not in user.contacts.all():
            return Response({"error": f"User {contact_to_remove.username} is not in your contacts"},
                            status=status.HTTP_400_BAD_REQUEST)


        with transaction.atomic():
            # Remove contact
            user.contacts.remove(contact_to_remove)
            notify_contact_action(user, contact_to_remove, 'CONTACT_REMOVE')

            # Find and deactivate private chat
            private_chat = PrivateChat.objects.filter(
                models.Q(user_1=user, user_2=contact_to_remove) |
                models.Q(user_1=contact_to_remove, user_2=user),
                is_active=True
            ).first()
            if private_chat:
                notify_private_chat_action(private_chat, 'PRIVATE_CHAT_REMOVE')
                private_chat.delete()

        return Response({"success": f"User {contact_to_remove.username} removed from your contacts"},
                        status=status.HTTP_200_OK)


