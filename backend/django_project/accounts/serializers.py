import logging
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from accounts.models import *
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.tokens import RefreshToken

from django.utils import timezone
from datetime import timedelta
from django.core.signing import TimestampSigner, SignatureExpired, BadSignature
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import force_str
from django.contrib.auth.tokens import PasswordResetTokenGenerator

DEFAULT_MESSAGE = {"message": "Invalid attempt. Try again later."}
logger = logging.getLogger(__name__)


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


def _check_password(password, password2, old_password=None, user=None, new_password=None):

    try:
        validate_password(password, user)
    except DjangoValidationError as e:
        raise serializers.ValidationError({"message": e.messages})

    if password != password2:
        raise serializers.ValidationError({"message": "Passwords don't match."})

    if old_password is not None:
        if password == old_password:
            raise serializers.ValidationError({"message": "New password must be different from the old password."})

        if user is None or not user.check_password(old_password):
            raise serializers.ValidationError({"message": "Old password is incorrect."})

    if new_password is not None and user is not None:
        if user.check_password(new_password):
            raise serializers.ValidationError({"message": "New password cannot be the old password."})


def ensure_new_email(user, email):

    if user.email.lower() == email.lower():
        raise serializers.ValidationError({"message": "New email must differ from the current one."})

    if User.objects.filter(email__iexact=email).exists():
        logger.warning("Attempt to change email address during email verification to an email already present in the system.")
        raise serializers.ValidationError(DEFAULT_MESSAGE)
    

def get_registered_user(attrs, auth):
    email = attrs["email"]
    user =  User.objects.filter(email__iexact=email).first()
    if user is None:
        logger.warning("%s attempt from an unregistered user: %s" % (auth, email))
        raise serializers.ValidationError(DEFAULT_MESSAGE)
    return user


def deny_unverified(user, auth):
    if not user.is_verified:
        logger.warning("%s attempt from an unverified user: %s" % (auth, user))
        raise serializers.ValidationError(DEFAULT_MESSAGE)


def deny_verified(user, auth):
    if user.is_verified:
        logger.warning("%s attempt from a verified user: %s" % (auth, user))
        raise serializers.ValidationError(DEFAULT_MESSAGE)


def validate_otp(user, attrs):

    if not user.otp or not user.otp_created_at or user.otp != attrs["otp"]:
        raise serializers.ValidationError({"message": "Invalid OTP."})

    if user.otp_created_at + timedelta(minutes=10) < timezone.now():
        raise serializers.ValidationError({"message": "The OTP has expired."})


def validate_reset_link_token(reset_link_token, attrs):
    try:
        pk = force_str(urlsafe_base64_decode(attrs["uid"]))
        user = User.objects.get(pk=pk)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        raise serializers.ValidationError("Invalid or expired reset link")

    if not reset_link_token.check_token(user, attrs["token"]):
        raise serializers.ValidationError("Invalid or expired reset link")
    
    return user


def get_pending_user_from_token(token, signer):
    try:
        user_id = signer.unsign(token, max_age=1800)
        user = User.objects.get(pk=user_id)
        deny_verified(user, "Pending user")  
        return user
        
    except (SignatureExpired, BadSignature, User.DoesNotExist):
        raise serializers.ValidationError(DEFAULT_MESSAGE)


class UserRegistrationSerializer(serializers.ModelSerializer):
    password2 = serializers.CharField(style={'input_type': 'password'}, write_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'name', 'password', 'password2', 'is_verified']
        extra_kwargs = {
            'password': {'write_only': True},
            'is_verified': {'read_only': True},
            'id': {'read_only': True}
        }

    def validate(self, attrs):
        password = attrs.get('password')
        password2 = attrs.get('password2')

        _check_password(password, password2, old_password=None, user=None, new_password=None)

        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        return user


class ChangeEmailSerializer(serializers.Serializer):

    token = serializers.CharField(max_length=128, write_only=True)
    email = serializers.EmailField()

    def validate(self, attrs):
        token = attrs.get("token")
        email = attrs["email"]
        signer = TimestampSigner(salt="email-verification")
        attrs["user"] = get_pending_user_from_token(token, signer)
        ensure_new_email(attrs["user"], email)
        attrs["email"] = email.lower()
        return attrs

    def save(self, **kwargs):
        user = self.validated_data["user"]
        user.email = self.validated_data["email"]
        user.save(update_fields=["email"])
        return user


class VerifyEmailSerializer(serializers.Serializer):

    email = serializers.EmailField()
    otp = serializers.CharField()

    def validate(self, attrs):
        user = get_registered_user(attrs, "Verify email")
        validate_otp(user, attrs)
        attrs["user"] = user
        return attrs

    def save(self, **kwargs):
        user = self.validated_data["user"]
        user.is_verified = True
        user.otp = None
        user.otp_created_at = None
        user.save()
        return user


class ResendOTPSerializer(serializers.Serializer):

    token = serializers.CharField(max_length=128)

    def validate(self, attrs):
        token = attrs.get("token")
        signer = TimestampSigner(salt="email-verification")
        attrs["user"] = get_pending_user_from_token(token, signer)

        return attrs


class UserLoginSerializer(serializers.Serializer):

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    tokens = serializers.SerializerMethodField()

    def get_tokens(self, obj):
        refresh = RefreshToken.for_user(obj["user"])
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }

    def validate(self, attrs):
        email = attrs.get('email')
        password = attrs.get('password')

        user = authenticate(request=self.context.get('request'), email=email, password=password)

        if not user:
            raise AuthenticationFailed({"message": "Email or password doesn't match. Please try again."})

        if not user.is_verified:
            raise PermissionDenied({"message": "Please verify your email address before logging in."})

        attrs['user'] = user
        return attrs

class UserNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['name']
        read_only_fields = fields


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['email', 'name', 'role']
        read_only_fields = ['email', 'name', 'role']


class UserChangePasswordSerializer(serializers.Serializer):

    old_password = serializers.CharField(max_length=255, style={'input_type': 'password'}, write_only=True)
    password = serializers.CharField(max_length=255, style={'input_type': 'password'}, write_only=True)
    password2 = serializers.CharField(max_length=255, style={'input_type': 'password'}, write_only=True)

    def validate(self, attrs):
        old_password = attrs.get('old_password')
        password = attrs.get('password')
        password2 = attrs.get('password2')
        user = self.context.get('user')
        _check_password(password, password2, old_password=old_password, user=user, new_password=None)

        return attrs

    def save(self, **kwargs):
        user = self.context.get('user')
        password = self.validated_data['password']
        user.set_password(password)
        user.save()
        return user


class UserLogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate(self, attrs):
        self.token = attrs['refresh']
        return attrs

    def save(self, **kwargs):
        try:
            RefreshToken(self.token).blacklist()
        except TokenError:
            raise serializers.ValidationError({"message": "Invalid or expired token."})


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=255)

    def validate(self, attrs):
        auth = "Forgot password"
        user = get_registered_user(attrs, auth)
        deny_unverified(user, auth)
        attrs["user"] = user
        return attrs


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(write_only=True, max_length=255, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, max_length=255, style={'input_type': 'password'})

    def validate(self, attrs):
        auth = "Reset password"
        new_password = attrs.get('password')
        new_password2 = attrs.get('password2')
        user = validate_reset_link_token(reset_link_token, attrs)
        deny_unverified(user, auth)
        _check_password(new_password, new_password2, old_password=None, user=user, new_password=new_password)
        attrs["user"] = user
        return attrs
    
    def save(self, **kwargs):
        user = self.validated_data["user"]
        password = self.validated_data['password']
        user.set_password(password)
        user.save()
        return user
    

class ValidateResetTokenSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()

    def validate(self, attrs):
        auth = "Validate reset token"
        user = validate_reset_link_token(reset_link_token, attrs)
        deny_unverified(user, auth)
        attrs["user"] = user
        return attrs

