from django.http import HttpResponse
from django.shortcuts import render
from django.utils.safestring import mark_safe
import json

# Create your views here.
def index(request):
    return HttpResponse('Hello this is a start!!')


def join_chat(request, chat_room, username):
    context = {
        'username': mark_safe(json.dumps(username)),
        'chat_room': mark_safe(json.dumps(chat_room))
    }

    return render(request, 'chats/join_chat.html', context)
