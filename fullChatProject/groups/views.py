import logging

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from Utils import notify_group_action
from chatroom.views import PermissionsCustom
from contacts.serializers import ContactSerializer
from groups.models import Group
from notifications.models import Notification
from users.models import CustomUser
from .serializers import GroupSerializer

logger = logging.getLogger(__name__)


class GroupView(PermissionsCustom):
    def get(self, request):
        """
        Retrieve group details or list of groups for the authenticated user:
        - group_id: Details of a specific group (if user is member or owner) : api/groups?group_id=125ewrwecd-1be2-4b8d-asdac-97a933c563e0
        - No query params: List all groups where user is member or owner : api/groups/
        """
        user = request.user
        group_id = request.query_params.get('group_id')

        if group_id:
            # Retrieve a specific group
            group = get_object_or_404(Group, id=group_id, is_active=True)
            if user not in group.members.all() and user != group.owner:
                return Response({"error": "You are not a member or owner of this group"},
                                status=status.HTTP_403_FORBIDDEN)
            serializer = GroupSerializer(group)
            return Response(serializer.data, status=status.HTTP_200_OK)

        # List all groups where user is member or owner
        groups = Group.objects.filter(Q(members=user) | Q(owner=user), is_active=True).select_related(
            'owner').prefetch_related('members').order_by('name')
        serializer = GroupSerializer(groups, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        """
        Create a new group for the authenticated user.
        - Body: {'name': string, 'avatar': file (optional), 'member_ids': [id, ...]}  : http://localhost:8000/api/groups/
        - At least one member is required, and members must be from the owner's contacts.
        """
        user = request.user

        logger.info(f"Request data: {request.data}")
        logger.info(f"Request FILES: {request.FILES}")
        logger.info(f"Request user: {user.username}")

        members_usernames = request.data.getlist('members')
        logger.info(f"Members usernames: {members_usernames}")

        if not members_usernames:
            logger.warning(f"Missing member_ids in POST request for user {user.username}")
            return Response({"error": "At least one member is required to create a group"},status=status.HTTP_400_BAD_REQUEST)

        # Validate that all members are in the owner's contacts
        invalid_members = [
            member_username for member_username in members_usernames
            if not user.contacts.filter(username=member_username, is_active=True).exists()
        ]
        if invalid_members:
            logger.warning(f"Users {invalid_members} are not in {user.username}'s contacts")
            return Response({"error": f"Users {invalid_members} are not in your contacts"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = GroupSerializer(data=request.data, context={'request': request})

        if serializer.is_valid():
            group = serializer.save(owner=user)
            logger.info(f"Serialized Group Data : {serializer.data}")
            notify_group_action(group, 'GROUP_CREATE')
            # Add members to the group
            new_members = CustomUser.objects.filter(username__in=members_usernames, is_active=True, is_staff=False, is_superuser=False)
            for member in new_members:
                if member not in group.members.all():
                    group.members.add(member)
                    notify_group_action(group, 'MEMBER_ADD', member.username)


            logger.info(f"Group {group.name} created by user {user.username} with {len(new_members)} members")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        logger.warning(f"Invalid data for group creation by user {user.username}: {serializer.errors}")
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        """
        Update a specific group (name and avatar only).
        - Body: {'group_id': uuid, 'name': string (optional), 'avatar': file (optional)}
        - Only the owner can update.
        """
        user = request.user
        group_id = request.data.get('group_id')
        if not group_id:
            return Response({"error": "group_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        group = get_object_or_404(Group, id=group_id, is_active=True)
        if group.owner != user:
            return Response({"error": "Only the group owner can update the group"}, status=status.HTTP_403_FORBIDDEN)

        serializer = GroupSerializer(group, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """
        Soft delete a specific group.
        - Body: {'group_id': uuid}
        - Only the owner can delete.
        """
        user = request.user
        group_id = request.data.get('group_id')
        if not group_id:
            return Response({"error": "group_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        group = get_object_or_404(Group, id=group_id, is_active=True)
        if group.owner != user:
            return Response({"error": "Only the group owner can delete the group"}, status=status.HTTP_403_FORBIDDEN)

        group.delete()
        return Response({"success": f"Group {group.name} deleted"}, status=status.HTTP_200_OK)


class GroupMembersView(PermissionsCustom):

    def get(self, request):
        """
        List all members of a specific group.
        - Query param: group_id (required)
        - Only accessible to group members or owner.
        """
        user = request.user
        group_id = request.query_params.get('group_id')
        if not group_id:
            return Response({"error": "group_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        group = get_object_or_404(Group, id=group_id, is_active=True)
        if user not in group.members.all() and user != group.owner:
            return Response({"error": "You are not a member or owner of this group"}, status=status.HTTP_403_FORBIDDEN)

        members = group.members.filter(is_active=True).order_by('username')
        serializer = ContactSerializer(members, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        """
        Add new members to a group.
        - Body: {'group_id': uuid, 'member_ids': [uuid, ...]}
        - Only the group owner can add members, and they must be from the owner's contacts.
        """
        user = request.user
        group_id = request.data.get('group_id')
        member_ids = request.data.get('member_ids', [])

        if not group_id:
            return Response({"error": "group_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        if not member_ids:
            return Response({"error": "member_ids is required"}, status=status.HTTP_400_BAD_REQUEST)

        group = get_object_or_404(Group, id=group_id, is_active=True)
        if user != group.owner:
            return Response({"error": "Only the group owner can add members"}, status=status.HTTP_403_FORBIDDEN)

        # Validate that all members are in the owner's contacts
        invalid_members = [
            member_id for member_id in member_ids
            if not user.contacts.filter(id=member_id, is_active=True).exists()
        ]
        if invalid_members:
            return Response({"error": f"Users {invalid_members} are not in your contacts"},
                            status=status.HTTP_400_BAD_REQUEST)

        # Add members to the group
        new_members = CustomUser.objects.filter(id__in=member_ids, is_active=True, is_staff=False, is_superuser=False)
        added_members = []
        for member in new_members:
            if member not in group.members.all():
                group.members.add(member)
                added_members.append(member)
                # Create GROUP_JOIN notification for the added member
                Notification.objects.create(
                    recipient=member,
                    notification_type='GROUP_JOIN',
                    group=group
                )

        if not added_members:
            return Response({"error": "No new members were added (already in group)"},
                            status=status.HTTP_400_BAD_REQUEST)

        return Response({"success": f"Added {len(added_members)} members to group {group.name}"},
                        status=status.HTTP_200_OK)

    def delete(self, request):
        """
        Remove a member from a group.
        - Body: {'group_id': uuid, 'member_id': uuid}
        - Only the group owner can remove members.
        """
        user = request.user
        group_id = request.data.get('group_id')
        member_id = request.data.get('member_id')

        if not group_id or not member_id:
            return Response({"error": "group_id and member_id are required"}, status=status.HTTP_400_BAD_REQUEST)

        group = get_object_or_404(Group, id=group_id, is_active=True)
        if user != group.owner:
            return Response({"error": "Only the group owner can remove members"}, status=status.HTTP_403_FORBIDDEN)

        member = get_object_or_404(CustomUser, id=member_id, is_active=True)
        if member not in group.members.all():
            return Response({"error": f"User {member.username} is not a member of this group"},
                            status=status.HTTP_400_BAD_REQUEST)

        group.members.remove(member)
        # Create GROUP_LEAVE notification for the removed member
        Notification.objects.create(
            recipient=member,
            notification_type='GROUP_LEAVE',
            group=group
        )
        return Response({"success": f"User {member.username} removed from group {group.name}"},
                        status=status.HTTP_200_OK)




