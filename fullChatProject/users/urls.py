from django.urls import path
from users import views

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('reset-password/', views.reset_password_request_view, name='reset_password'),
    path('reset-password/done/', views.password_reset_done_view, name='password_reset_done'),
    path('reset-password/<int:user_id>/<str:token>/', views.change_password_view, name='change_password'),
]