import logging
import uuid
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.messages import get_messages
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie

from websocketChatProject import settings
from .forms import RegisterForm, LoginForm, ResetPasswordRequestForm, ResetPasswordForm
from .models import CustomUser, PasswordResetRequest
from rest_framework_simplejwt.tokens import RefreshToken

logger = logging.getLogger(__name__)


@ensure_csrf_cookie
def register_view(request):
    if request.user.is_authenticated:
        return redirect('user_index')

    if request.method == 'POST':
        form = RegisterForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            logger.info(f"User {user.username} registered successfully.")
            messages.success(request, 'Registration successful! Please log in.')
            return redirect('login')
        else:
            logger.warning("Registration failed due to invalid form data.")
    else:
        form = RegisterForm()

    return render(request, 'users/register.html', {'form': form, 'title': 'Register'})


@ensure_csrf_cookie
def login_view(request):
    if request.user.is_authenticated:
        return redirect('user_index')

    get_messages(request).used = True

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None:
                # set session
                login(request, user)

                # generate token
                refresh = RefreshToken.for_user(user)
                tokens = {
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                }
                logger.info(f"User {user.username} logged in successfully.")
                messages.success(request, 'Login successful!')

                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse(tokens)

                return redirect('user_index')

            else:
                logger.warning("Login failed: Invalid credentials.")
                messages.error(request, 'Invalid username or password.')
        else:
            logger.warning("Login failed: Invalid form data.")
    else:
        form = LoginForm()

    return render(request, 'users/login.html', {'form': form, 'title': 'Login'})


@ensure_csrf_cookie
def logout_view(request):
    if not request.user.is_authenticated:
        return redirect('login')

    if request.user.is_authenticated:
        logger.info(f"User {request.user.username} logged out.")
        logout(request)
        messages.success(request, 'You have been logged out.')
        get_messages(request).used = True
    return redirect('login')


@ensure_csrf_cookie
def reset_password_request_view(request):
    if request.user.is_authenticated:
        return redirect('user_index')

    if request.method == 'POST':
        form = ResetPasswordRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            try:
                user = CustomUser.objects.get(email=email)
                # Check for recent reset requests (within 30 minutes)
                thirty_minutes_ago = timezone.now() - timedelta(minutes=30)
                recent_request = PasswordResetRequest.objects.filter(
                    user=user,
                    created_at__gte=thirty_minutes_ago,
                    is_used=False
                ).exists()

                if recent_request:
                    logger.warning(f"Password reset request denied for {email}: Recent request exists.")
                    messages.error(
                        request,
                        'A password reset link was recently sent. Please check your email or try again later.'
                    )
                else:
                    # Generate a unique token
                    token = str(uuid.uuid4())
                    reset_request = PasswordResetRequest.objects.create(user=user, token=token)

                    # Send email with reset link
                    reset_path = reverse('change_password', kwargs={'user_id': user.id, 'token': token})
                    reset_url = request.build_absolute_uri(reset_path)
                    subject = 'Password Reset Request'
                    message = f'Click the link to reset your password: {reset_url}\nThis link will expire in 30 minutes.'
                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        [email],
                        fail_silently=False,
                    )
                    logger.info(f"Password reset email sent to {email}.")
                    return redirect('password_reset_done')
            except CustomUser.DoesNotExist:
                logger.warning(f"Password reset requested for non-existent email: {email}.")
                messages.error(request, 'No user found with this email.')
        else:
            logger.warning("Password reset request failed: Invalid form data.")
    else:
        form = ResetPasswordRequestForm()

    return render(request, 'users/reset_password.html', {'form': form, 'title': 'Reset Password'})


@ensure_csrf_cookie
def password_reset_done_view(request):
    if request.user.is_authenticated:
        return redirect('user_index')
    return render(request, 'users/password_reset_done.html', {'title': 'Password Reset Email Sent'})


@ensure_csrf_cookie
def change_password_view(request, user_id, token):
    if request.user.is_authenticated:
        return redirect('user_index')

    reset_request = PasswordResetRequest.objects.filter(user_id=user_id, token=token, is_used=False).first()
    if not reset_request or timezone.now() - reset_request.created_at > timedelta(minutes=30):
        logger.warning(f"Invalid or expired password reset link for user_id: {user_id}, token: {token}.")
        messages.error(request, 'This link has expired or is invalid.')
        return render(request, 'users/change_password.html', {
            'title': 'Set New Password',
            'form': None,
            'user_id': user_id,
            'token': token
        })

    if request.method == 'POST':
        form = ResetPasswordForm(user=reset_request.user, data=request.POST)
        if form.is_valid():
            reset_request.user.set_password(form.cleaned_data['new_password1'])
            reset_request.user.save()
            reset_request.is_used = True
            reset_request.save()
            reset_request.delete()
            logger.info(f"Password reset successfully for user_id: {user_id}.")
            messages.success(request, 'Password reset successfully. Please log in.')
            return redirect('login')
        else:
            logger.warning(f"Password reset failed for user_id: {user_id}: Invalid form data.")
    else:
        form = ResetPasswordForm(user=reset_request.user)

    return render(request, 'users/change_password.html', {
        'form': form,
        'title': 'Set New Password',
        'user_id': user_id,
        'token': token
    })
