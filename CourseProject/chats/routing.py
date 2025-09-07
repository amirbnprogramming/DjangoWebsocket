from django.urls import path

from chats.consumers import ChatConsumer

websocket_urlpatterns = [
    path('ws/chat/<str:chat_room>/<str:username>/', ChatConsumer.as_asgi())
]
