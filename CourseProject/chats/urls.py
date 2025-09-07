from django.urls import path

from chats import views

urlpatterns = [
    path('', views.index, name='index'),
    path('join-chat/<str:chat_room>/<str:username>', views.join_chat, name='join_chat'),
]