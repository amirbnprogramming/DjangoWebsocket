import logging

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max, Q, F
from django.db.models.functions import Coalesce
from django.shortcuts import redirect, render
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from contacts.serializers import ContactSerializer
from groups.models import Group
from groups.serializers import GroupSerializer
from private_chats.models import PrivateChat
from private_chats.serializers import PrivateChatSerializer
from .serializers import UserProfileSerializer

logger = logging.getLogger(__name__)
CustomUser = get_user_model()


@login_required
def user_index(request):
    if not request.user.is_authenticated:
        # Clear all flash messages before rendering the page
        storage = messages.get_messages(request)
        storage.used = True  # Mark messages as used to clear them
        for message in storage:  # Iterate to ensure all messages are consumed
            pass
        return redirect('login')
    return render(request, 'chatroom/user_index.html')


class PermissionsCustom(APIView):
    # permission_classes = [AllowAny]
    permission_classes = [IsAuthenticated]
    # renderer_classes = [JSONRenderer]


# Current logged-in user profile data : username, id, avatar , ...
class CurrentUserProfileView(PermissionsCustom):

    def get(self, request):
        serializer = UserProfileSerializer(request.user, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)


# Current logged-in user data : groups , private chats , contacts or all
class UnifiedListAPIView(PermissionsCustom):

    def get(self, request):
        try:
            user = request.user
            data = {}
            response_type = request.query_params.get('type', 'all')

            if response_type in ['all', 'groups']:
                groups = Group.objects.filter(is_active=True).filter(
                    Q(members=user) | Q(owner=user)
                ).annotate(
                    total_members=Count('members', distinct=True),
                    last_message_time=Max('messages__timestamp')
                ).order_by(
                    F('last_message_time').desc(nulls_last=True),
                    '-updated_at'
                )
                data['groups'] = GroupSerializer(groups, many=True, context={'request': request}).data
            if response_type in ['all', 'chats']:
                chats = PrivateChat.objects.filter(is_active=True).filter(
                    Q(user_1=user) | Q(user_2=user)
                ).annotate(
                    last_message_time=Max('messages__timestamp')
                ).order_by(
                    F('last_message_time').desc(nulls_last=True),
                    '-updated_at'
                )
                data['private_chats'] = PrivateChatSerializer(chats, many=True, context={'request': request}).data

            if response_type in ['all', 'contacts']:
                contacts = user.contacts.all()
                data['contacts'] = ContactSerializer(contacts, many=True, context={'request': request}).data

            logger.info(
                f"Retrieved {len(data.get('groups', []))} groups, "
                f"{len(data.get('private_chats', []))} private chats, "
                f"{len(data.get('contacts', []))} contacts for user {user.username}"
            )
            return Response(data, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error retrieving data for user {request.user.username}: {str(e)}")
            return Response(
                {"error": "An error occurred while retrieving data."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# Searching Data
class UniversalSearchAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user = request.user
            query = request.query_params.get('q', '').strip()
            response_type = request.query_params.get('type', 'all').lower()
            valid_types = ['all', 'users', 'contacts', 'groups', 'chats', 'sidebar-search']

            # Validate response type
            if response_type not in valid_types:
                logger.warning(f"Invalid response type '{response_type}' for user {user.username}")
                return Response(
                    {"error": "Invalid response type. Use 'all', 'users', 'contacts', 'groups', or 'chats'"},
                    status=status.HTTP_400_BAD_REQUEST)

            # Require minimum query length for users and contacts
            if response_type in ['all', 'users', 'contacts'] and len(query) < 2:
                return Response({"error": "Query too short. Minimum 2 characters required."},
                                status=status.HTTP_400_BAD_REQUEST)
            if response_type in ['groups', 'chats'] and not query:
                return Response({"error": "No query provided for groups or chats."},
                                status=status.HTTP_400_BAD_REQUEST)

            results = {}

            # Search in sidebar
            if response_type in ['type', 'sidebar-search']:
                results = {}
                contacts = user.contacts.filter(
                    Q(username__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query),
                    is_active=True
                ).order_by('username')
                results['contacts'] = ContactSerializer(contacts, many=True, context={'request': request}).data

                groups = Group.objects.filter(
                    Q(is_active=True) & (Q(members=user) | Q(owner=user)) & Q(name__icontains=query)
                ).select_related('owner').prefetch_related('members').annotate(
                    total_members=Count('members'),
                    last_message_time=Max('messages__timestamp', filter=Q(messages__is_active=True))
                ).order_by(
                    Coalesce('last_message_time', 'updated_at').desc()
                )
                results['groups'] = GroupSerializer(groups, many=True, context={'request': request}).data

                results['private_chats'] = []

            # Search in users (site-wide, excluding superusers)
            if response_type in ['all', 'users']:
                users = CustomUser.objects.filter(
                    Q(username__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query),
                    is_active=True,
                    is_superuser=False
                ).exclude(id=user.id)
                results['users'] = ContactSerializer(users, many=True, context={'request': request}).data

            # Search in contacts
            if response_type in ['all', 'contacts']:
                contacts = user.contacts.filter(
                    Q(username__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query),
                    is_active=True
                ).order_by('username')
                results['contacts'] = ContactSerializer(contacts, many=True, context={'request': request}).data

            # Search in groups
            if response_type in ['all', 'groups']:
                groups = Group.objects.filter(
                    Q(is_active=True) & (Q(members=user) | Q(owner=user)) & Q(name__icontains=query)
                ).select_related('owner').prefetch_related('members').annotate(
                    total_members=Count('members'),
                    last_message_time=Max('messages__timestamp',
                                          filter=Q(messages__is_active=True))
                ).order_by(
                    Coalesce('last_message_time', 'updated_at').desc()
                )
                results['groups'] = GroupSerializer(groups, many=True, context={'request': request}).data

            # Search in private chats
            if response_type in ['all', 'chats']:
                private_chats = PrivateChat.objects.filter(
                    Q(is_active=True) & (Q(user_1=user) | Q(user_2=user))
                ).filter(
                    Q(user_1__username__icontains=query) | Q(user_1__first_name__icontains=query) |
                    Q(user_1__last_name__icontains=query) |
                    Q(user_2__username__icontains=query) | Q(user_2__first_name__icontains=query) |
                    Q(user_2__last_name__icontains=query)
                ).select_related('user_1', 'user_2').annotate(
                    last_message_time=Max('messages__timestamp',
                                          filter=Q(messages__is_active=True))
                ).order_by(
                    Coalesce('last_message_time', 'updated_at').desc()
                )
                results['private_chats'] = PrivateChatSerializer(private_chats, many=True,
                                                                 context={'request': request}).data

            # Log the retrieved data
            logger.info(
                f"Search query '{query}' with type '{response_type}' returned "
                f"{len(results.get('users', []))} users, "
                f"{len(results.get('contacts', []))} contacts, "
                f"{len(results.get('groups', []))} groups, "
                f"{len(results.get('private_chats', []))} private chats for user {user.username}"
            )

            # If no data is returned, add a message
            if not any(results.values()):
                return Response({"results": {}, "error": "No data found for the requested type or query"},
                                status=status.HTTP_200_OK)

            return Response({"results": results}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error searching for user {request.user.username}: {str(e)}")
            return Response(
                {"error": "An error occurred while searching."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


from django.shortcuts import render


def handler404(request, exception):
    return render(request, '404.html', status=404)


def handler500(request):
    return render(request, '500.html', status=500)


def handler403(request, exception):
    return render(request, '403.html', status=403)


def handler400(request, exception):
    return render(request, '400.html', status=400)
