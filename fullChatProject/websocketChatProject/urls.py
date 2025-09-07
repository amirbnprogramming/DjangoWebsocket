from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

# handler404 = 'chatroom.views.handler404'
# handler500 = 'chatroom.views.handler500'
# handler403 = 'chatroom.views.handler403'
# handler400 = 'chatroom.views.handler400'

urlpatterns = [
  path('admin/', admin.site.urls),
  path('', include('chatroom.urls')),
  path('user/', include('users.urls')),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT) + static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)

