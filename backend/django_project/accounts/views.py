from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView

from .serializers import *
from . emails import *
from rest_framework.throttling import ScopedRateThrottle
import secrets
from accounts.emails import Util
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import Throttled

from django.shortcuts import render
from rest_framework.permissions import IsAuthenticated
from datetime import timedelta
from django.core.signing import TimestampSigner
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.encoding import force_bytes, force_str
from django.views.decorators.cache import never_cache


def register(request):
    return render(request, "accounts/register.html")


def verify_email(request):
    return render(request, "accounts/verify_email.html")


def change_email(request):
    return render(request, "accounts/change_email.html")


def login(request):
    return render(request, "accounts/login.html")


def forgot_password(request):
    return render(request, "accounts/forgot_password.html")

@never_cache
def reset_password(request, uid, token):
    return render(request, "accounts/reset_password.html", context={"uid": uid, "token": token})


def send_otp(user):
    digits = '0123456789'
    user.otp = ''.join(secrets.choice(digits) for _ in range(6)) 
    user.otp_created_at = timezone.now()
    user.save()

    content = render_to_string("emails/otp_email.txt", context={"otp": user.otp})
    return Util.send_email(subject="User OTP.", content=content, to_email=user.email)


class ResetLinkTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "reset_password"

    def _make_hash_value(self, user, timestamp):
        return (
            str(user.pk) + 
            user.password +
            str(timestamp) + 
            str(user.is_active)
        )


reset_link_token = ResetLinkTokenGenerator()


def send_reset_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = reset_link_token.make_token(user)
    link = f"{settings.FRONTEND_URL}/reset-password/{uid}/{token}"

    content = render_to_string("emails/reset_password_email.txt", context={"link": link})
    return Util.send_email(subject="Reset Password", content=content, to_email=user.email)


def let_otp_cooldown(user):
    if user.otp_created_at is None:
        return 
    
    if not (user.otp_created_at + timedelta(minutes=1) < timezone.now()):
        raise Throttled(wait=60, detail="It has not been up to a minute since the last request.")
    

class UserRegistrationView(APIView):

    @extend_schema(request=UserRegistrationSerializer)
    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        id = str(user.id)
        signer = TimestampSigner(salt="email-verification")
        value = signer.sign(id)

        if send_otp(user):
            return Response(
                {"status": "success", "token": value, "message": "User registered successfully"},
                status=status.HTTP_201_CREATED,
            )
    

        return Response(
            {"message": "Failure sending email", "token": value},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class VerifyEmailView(GenericAPIView):

    @extend_schema(request=VerifyEmailSerializer)
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"status": "success", "message": "Email verified successfully."},
            status=status.HTTP_200_OK,
        )


class ChangeEmailView(GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'low_usage'
    serializer_class = ChangeEmailSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        let_otp_cooldown(user)
        
        if send_otp(user):
            return Response(
                {"status": "success", "message": "User email updated successfully and new OTP sent"},
                status=status.HTTP_200_OK,
            )
        return Response(
            {"message": "Failure sending email"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class ResendOTPView(GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'low_usage'
    serializer_class = ResendOTPSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        let_otp_cooldown(user)

        if send_otp(user):
            return Response(
                {"status": "success", "message": "OTP resent successfully"},
                status=status.HTTP_200_OK,
            )

        return Response(
            {"message": "Failure sending email"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


class UserLoginView(GenericAPIView):

    @extend_schema(request=UserLoginSerializer)
    def post(self, request):
        serializer = UserLoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserProfileSerializer)
    def get(self, request):
        serializer = UserProfileSerializer(request.user, context={"request": request})
        return Response(serializer.data)


class UserChangePasswordView(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=UserChangePasswordSerializer)
    def post(self, request):
        serializer = UserChangePasswordSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"status": "success", "message": "Password updated successfully"}, status.HTTP_200_OK)


class ForgotPasswordView(GenericAPIView):

    @extend_schema(request=ForgotPasswordSerializer)
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)

        if serializer.is_valid(raise_exception=False):

            user = serializer.validated_data["user"]

            if not send_reset_link(user):
                logger.error("Failed to send reset email to %s", user)

        return Response(
            {"status": "success", "message": "If the account exists, a reset link has been sent"},
            status=status.HTTP_200_OK,
        )


class ResetPasswordView(GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'low_usage'

    @extend_schema(request=ResetPasswordSerializer)
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"status": "success", "message": "Password reset successfully."}, status=status.HTTP_200_OK)


class ValidateResetTokenView(GenericAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'low_usage'

    @extend_schema(request=ValidateResetTokenSerializer)
    def post(self, request):
        serializer = ValidateResetTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"status": "success", "message": "Data validated successfully."}, status=status.HTTP_200_OK)



class UserLogoutView(GenericAPIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=UserLogoutSerializer)
    def post(self, request):
        serializer = UserLogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)