from django.urls import path

from contacts.views import ContactsView
from custom_messages.views import MessageView
from groups.views import GroupView, GroupMembersView
from notifications.views import NotificationView
from private_chats.views import PrivateChatView
from .views import user_index, CurrentUserProfileView, UniversalSearchAPIView, UnifiedListAPIView

urlpatterns = [
    path('', user_index, name='user_index'),

    path('api/user/profile/', CurrentUserProfileView.as_view(), name='current_user_profile'),
    path('api/user/unified-list-items/', UnifiedListAPIView.as_view(), name='unified-list'),
    path('api/universal/search/', UniversalSearchAPIView.as_view(), name='universal-search'),
    path('api/contacts/', ContactsView.as_view(), name='contacts'),
    path('api/groups/', GroupView.as_view(), name='group'),
    path('api/group-members/', GroupMembersView.as_view(), name='group-members'),
    path('api/private-chats/', PrivateChatView.as_view(), name='private-chat'),
    path('api/messages/', MessageView.as_view(), name='messages'),
    path('api/notifications/', NotificationView.as_view(), name='notification'),

]
