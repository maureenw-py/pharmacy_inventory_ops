from django.urls import path
from . import views
from .views import *
from rest_framework_simplejwt.views import (TokenObtainPairView, TokenRefreshView)


urlpatterns = [
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('register/', UserRegistrationView.as_view(), name='api-register'),
    path('verify-email/', VerifyEmailView.as_view(), name='api-verify-email'),
    path('resend-otp/', ResendOTPView.as_view(), name='resend-otp'),
    path('change-email/', ChangeEmailView.as_view(), name='api-change-email'),
    path('login/', UserLoginView.as_view(), name='api-login'),
    path('profile/', UserProfileView.as_view(), name='profile'),
    path('profile/change-password/', UserChangePasswordView.as_view(), name='change-password'),
    path('logout/', UserLogoutView.as_view(), name='logout'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='api-forgot-password'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),
    path('validate-reset-token/', ValidateResetTokenView.as_view(), name='validate-reset-token'),
    
    path('pages/register/', views.register, name='register'),
    path('pages/verify-email/', views.verify_email, name='verify-email'),
    path('pages/change-email/', views.change_email, name='change-email'),
    path('pages/login/', views.login, name='login'),
    path('pages/forgot-password/', views.forgot_password, name='forgot-password'),
    path('pages/reset-password/', views.forgot_password, name='forgot-password-redirect'),
    path('pages/reset-password/<str:uid>/<str:token>/', views.reset_password, name='reset-password'),
]

