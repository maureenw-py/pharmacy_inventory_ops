from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.signing import TimestampSigner
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from accounts.serializers import (
    DEFAULT_MESSAGE,
    ChangeEmailSerializer,
    ForgotPasswordSerializer,
    ResendOTPSerializer,
    ResetLinkTokenGenerator,
    ResetPasswordSerializer,
    UserChangePasswordSerializer,
    UserLoginSerializer,
    UserLogoutSerializer,
    UserNameSerializer,
    UserProfileSerializer,
    UserRegistrationSerializer,
    ValidateResetTokenSerializer,
    VerifyEmailSerializer,
    _check_password,
    deny_unverified,
    deny_verified,
    ensure_new_email,
    get_pending_user_from_token,
    get_registered_user,
    reset_link_token,
    validate_otp,
    validate_reset_link_token,
)

User = get_user_model()

PASSWORD = "!SuperStrong1234"
NEW_PASSWORD = "!BrandNewPass5678"
WRONG_PASSWORD = "!WrongPass9999"
INVALID_LINK = ["Invalid or expired reset link"]
LOGGER_NAME = "accounts.serializers"

VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


def make_user(email="requester@gmail.com", name="Requester", verified=False, **extra):
    user = User.objects.create_user(email=email, name=name, password=PASSWORD)
    user.is_verified = verified
    for key, value in extra.items():
        setattr(user, key, value)
    user.save()
    return user


def make_uid(user):
    return urlsafe_base64_encode(force_bytes(user.pk))


def make_signed_token(user, signer=None):
    signer = signer or TimestampSigner(salt="email-verification")
    return signer.sign(str(user.pk))


class ResetLinkTokenGeneratorTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)
        cls.other_user = make_user(email="other@gmail.com", name="Other", verified=True)

    def setUp(self):
        self.generator = ResetLinkTokenGenerator()

    def test_hash_value_matches_expected(self):
        timestamp = 123456
        expected = str(self.user.pk) + self.user.password + str(timestamp) + str(self.user.is_active)
        self.assertEqual(self.generator._make_hash_value(self.user, timestamp), expected)

    def test_token_invalidated_after_password_change(self):
        token = self.generator.make_token(self.user)
        self.assertTrue(self.generator.check_token(self.user, token))
        self.user.set_password(NEW_PASSWORD)
        self.user.save()
        self.assertFalse(self.generator.check_token(self.user, token))

    def test_token_invalidated_when_is_active_changes(self):
        token = self.generator.make_token(self.user)
        self.assertTrue(self.generator.check_token(self.user, token))
        self.user.is_active = not self.user.is_active
        self.user.save()
        self.assertFalse(self.generator.check_token(self.user, token))

    def test_tokens_differ_for_different_users(self):
        token = self.generator.make_token(self.user)
        other_token = self.generator.make_token(self.other_user)
        self.assertNotEqual(token, other_token)
        self.assertFalse(self.generator.check_token(self.other_user, token))


@override_settings(AUTH_PASSWORD_VALIDATORS=VALIDATORS)
class CheckPasswordTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def test_raises_when_django_validation_fails(self):
        with patch("accounts.serializers.validate_password") as mock_validate:
            mock_validate.side_effect = DjangoValidationError(["Too weak.", "Too common."])
            with self.assertRaises(serializers.ValidationError) as ctx:
                _check_password(NEW_PASSWORD, NEW_PASSWORD)
        self.assertEqual(ctx.exception.detail, {"message": ["Too weak.", "Too common."]})

    def test_raises_for_real_weak_password(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password("123", "123")
        self.assertIn("message", ctx.exception.detail)
        self.assertIsInstance(ctx.exception.detail["message"], list)

    def test_raises_when_passwords_do_not_match(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password(NEW_PASSWORD, NEW_PASSWORD + "x")
        self.assertEqual(ctx.exception.detail, {"message": "Passwords don't match."})

    def test_raises_when_password_equals_old_password(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password(PASSWORD, PASSWORD, old_password=PASSWORD, user=self.user)
        self.assertEqual(
            ctx.exception.detail,
            {"message": "New password must be different from the old password."},
        )

    def test_raises_when_old_password_incorrect(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password(NEW_PASSWORD, NEW_PASSWORD, old_password=WRONG_PASSWORD, user=self.user)
        self.assertEqual(ctx.exception.detail, {"message": "Old password is incorrect."})

    def test_raises_when_new_password_matches_current_password(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password(PASSWORD, PASSWORD, user=self.user, new_password=PASSWORD)
        self.assertEqual(
            ctx.exception.detail,
            {"message": "New password cannot be the old password."},
        )

    def test_does_not_raise_when_everything_valid(self):
        self.assertIsNone(
            _check_password(NEW_PASSWORD, NEW_PASSWORD, old_password=PASSWORD, user=self.user)
        )
        self.assertIsNone(
            _check_password(NEW_PASSWORD, NEW_PASSWORD, user=self.user, new_password=NEW_PASSWORD)
        )

    def test_works_with_user_none(self):
        self.assertIsNone(_check_password(NEW_PASSWORD, NEW_PASSWORD, user=None))

    def test_old_password_with_user_none_raises_validation_error(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password(NEW_PASSWORD, NEW_PASSWORD, old_password=PASSWORD, user=None)
        self.assertEqual(ctx.exception.detail, {"message": "Old password is incorrect."})

    def test_new_password_with_user_none_does_not_raise(self):
        self.assertIsNone(
            _check_password(NEW_PASSWORD, NEW_PASSWORD, user=None, new_password=NEW_PASSWORD)
        )

    def test_django_validation_error_takes_precedence_over_mismatch(self):
        with patch("accounts.serializers.validate_password") as mock_validate:
            mock_validate.side_effect = DjangoValidationError(["Django says no."])
            with self.assertRaises(serializers.ValidationError) as ctx:
                _check_password(NEW_PASSWORD, "different")
        self.assertEqual(ctx.exception.detail, {"message": ["Django says no."]})

    def test_same_as_old_takes_precedence_over_incorrect_old(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            _check_password(WRONG_PASSWORD, WRONG_PASSWORD, old_password=WRONG_PASSWORD, user=self.user)
        self.assertEqual(
            ctx.exception.detail,
            {"message": "New password must be different from the old password."},
        )


class EnsureNewEmailTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=False)
        cls.other_user = make_user(email="taken@gmail.com", name="Taken", verified=True)

    def test_raises_when_email_equals_current_ignoring_case(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            ensure_new_email(self.user, self.user.email.upper())
        self.assertEqual(
            ctx.exception.detail,
            {"message": "New email must differ from the current one."},
        )

    def test_raises_default_message_when_email_belongs_to_another_user_ignoring_case(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            ensure_new_email(self.user, self.other_user.email.upper())
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_logs_warning_on_duplicate_email(self):
        with self.assertLogs(LOGGER_NAME, level="WARNING") as logs:
            with self.assertRaises(serializers.ValidationError):
                ensure_new_email(self.user, self.other_user.email)
        self.assertEqual(len(logs.records), 1)
        self.assertIn("already present in the system", logs.output[0])

    def test_does_not_raise_for_unused_email(self):
        self.assertIsNone(ensure_new_email(self.user, "unused@gmail.com"))


class GetRegisteredUserTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def test_raises_default_message_and_logs_when_no_user(self):
        with self.assertLogs(LOGGER_NAME, level="WARNING") as logs:
            with self.assertRaises(serializers.ValidationError) as ctx:
                get_registered_user({"email": "ghost@gmail.com"}, "Test auth")
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)
        self.assertIn("Test auth", logs.output[0])
        self.assertIn("ghost@gmail.com", logs.output[0])

    def test_returns_user_when_found(self):
        result = get_registered_user({"email": self.user.email}, "Test auth")
        self.assertEqual(result, self.user)

    def test_lookup_is_case_insensitive(self):
        result = get_registered_user({"email": self.user.email.upper()}, "Test auth")
        self.assertEqual(result, self.user)


class DenyUnverifiedTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.unverified = make_user(email="unverified@gmail.com", verified=False)
        cls.verified = make_user(email="verified@gmail.com", verified=True)

    def test_raises_and_logs_when_user_unverified(self):
        with self.assertLogs(LOGGER_NAME, level="WARNING") as logs:
            with self.assertRaises(serializers.ValidationError) as ctx:
                deny_unverified(self.unverified, "Test auth")
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)
        self.assertIn("Test auth", logs.output[0])
        self.assertIn("unverified user", logs.output[0])

    def test_does_not_raise_when_user_verified(self):
        self.assertIsNone(deny_unverified(self.verified, "Test auth"))


class DenyVerifiedTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.unverified = make_user(email="unverified@gmail.com", verified=False)
        cls.verified = make_user(email="verified@gmail.com", verified=True)

    def test_raises_and_logs_when_user_verified(self):
        with self.assertLogs(LOGGER_NAME, level="WARNING") as logs:
            with self.assertRaises(serializers.ValidationError) as ctx:
                deny_verified(self.verified, "Test auth")
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)
        self.assertIn("Test auth", logs.output[0])
        self.assertIn("verified user", logs.output[0])

    def test_does_not_raise_when_user_unverified(self):
        self.assertIsNone(deny_verified(self.unverified, "Test auth"))


class ValidateOtpTests(TestCase):

    def setUp(self):
        self.now = timezone.now()
        self.patcher = patch("accounts.serializers.timezone.now", return_value=self.now)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def make_user(self, otp="123456", age=timedelta(minutes=1)):
        return SimpleNamespace(otp=otp, otp_created_at=self.now - age)

    def test_raises_invalid_otp_when_wrong(self):
        user = self.make_user()
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_otp(user, {"otp": "000000"})
        self.assertEqual(ctx.exception.detail, {"message": "Invalid OTP."})

    def test_raises_expired_when_correct_but_expired(self):
        user = self.make_user(age=timedelta(minutes=30))
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_otp(user, {"otp": "123456"})
        self.assertEqual(ctx.exception.detail, {"message": "The OTP has expired."})

    def test_wrong_and_expired_returns_invalid_otp(self):
        user = self.make_user(age=timedelta(minutes=30))
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_otp(user, {"otp": "000000"})
        self.assertEqual(ctx.exception.detail, {"message": "Invalid OTP."})

    def test_does_not_raise_when_correct_and_within_ten_minutes(self):
        user = self.make_user(age=timedelta(minutes=5))
        self.assertIsNone(validate_otp(user, {"otp": "123456"}))

    def test_boundary_just_under_ten_minutes_is_valid(self):
        user = self.make_user(age=timedelta(minutes=9, seconds=59))
        self.assertIsNone(validate_otp(user, {"otp": "123456"}))

    def test_boundary_exactly_ten_minutes_is_valid(self):
        user = self.make_user(age=timedelta(minutes=10))
        self.assertIsNone(validate_otp(user, {"otp": "123456"}))

    def test_boundary_just_over_ten_minutes_is_expired(self):
        user = self.make_user(age=timedelta(minutes=10, seconds=1))
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_otp(user, {"otp": "123456"})
        self.assertEqual(ctx.exception.detail, {"message": "The OTP has expired."})

    def test_raises_invalid_otp_when_stored_otp_is_none(self):
        user = SimpleNamespace(otp=None, otp_created_at=self.now)
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_otp(user, {"otp": "123456"})
        self.assertEqual(ctx.exception.detail, {"message": "Invalid OTP."})

    def test_raises_invalid_otp_when_otp_created_at_is_none(self):
        user = SimpleNamespace(otp="123456", otp_created_at=None)
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_otp(user, {"otp": "123456"})
        self.assertEqual(ctx.exception.detail, {"message": "Invalid OTP."})


class ValidateResetLinkTokenTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def setUp(self):
        self.uid = make_uid(self.user)
        self.token = reset_link_token.make_token(self.user)

    def test_raises_when_uid_is_bad_base64(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_reset_link_token(reset_link_token, {"uid": "!!!", "token": self.token})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_raises_when_uid_is_non_numeric(self):
        uid = urlsafe_base64_encode(b"abc")
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_reset_link_token(reset_link_token, {"uid": uid, "token": self.token})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_raises_when_user_does_not_exist(self):
        uid = urlsafe_base64_encode(b"999999")
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_reset_link_token(reset_link_token, {"uid": uid, "token": self.token})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_raises_when_token_is_wrong(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_reset_link_token(reset_link_token, {"uid": self.uid, "token": "wrong-token"})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_raises_when_token_is_expired(self):
        future = datetime.now() + timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT + 10)
        with patch.object(ResetLinkTokenGenerator, "_now", return_value=future):
            with self.assertRaises(serializers.ValidationError) as ctx:
                validate_reset_link_token(
                    reset_link_token, {"uid": self.uid, "token": self.token}
                )
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_raises_when_token_already_used(self):
        self.user.set_password(NEW_PASSWORD)
        self.user.save()
        with self.assertRaises(serializers.ValidationError) as ctx:
            validate_reset_link_token(reset_link_token, {"uid": self.uid, "token": self.token})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_returns_user_when_link_valid(self):
        result = validate_reset_link_token(reset_link_token, {"uid": self.uid, "token": self.token})
        self.assertEqual(result, self.user)


class GetPendingUserFromTokenTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=False)

    def setUp(self):
        self.signer = TimestampSigner(salt="email-verification")
        self.token = make_signed_token(self.user, self.signer)

    def test_raises_when_token_tampered(self):
        last = "A" if self.token[-1] != "A" else "B"
        tampered = self.token[:-1] + last
        with self.assertRaises(serializers.ValidationError) as ctx:
            get_pending_user_from_token(tampered, self.signer)
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_raises_when_token_expired(self):
        with patch("django.core.signing.time.time", return_value=1_000_000):
            token = make_signed_token(self.user, self.signer)
        with patch("django.core.signing.time.time", return_value=1_000_000 + 1801):
            with self.assertRaises(serializers.ValidationError) as ctx:
                get_pending_user_from_token(token, self.signer)
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_token_at_1800_second_boundary_is_valid(self):
        with patch("django.core.signing.time.time", return_value=1_000_000):
            token = make_signed_token(self.user, self.signer)
        with patch("django.core.signing.time.time", return_value=1_000_000 + 1800):
            result = get_pending_user_from_token(token, self.signer)
        self.assertEqual(result, self.user)

    def test_raises_when_user_already_verified(self):
        self.user.is_verified = True
        self.user.save()
        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            with self.assertRaises(serializers.ValidationError) as ctx:
                get_pending_user_from_token(self.token, self.signer)
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_raises_when_user_does_not_exist(self):
        token = self.signer.sign("999999")
        with self.assertRaises(serializers.ValidationError) as ctx:
            get_pending_user_from_token(token, self.signer)
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_returns_user_when_token_valid_and_user_unverified(self):
        result = get_pending_user_from_token(self.token, self.signer)
        self.assertEqual(result, self.user)


@override_settings(AUTH_PASSWORD_VALIDATORS=VALIDATORS)
class UserRegistrationSerializerTests(TestCase):

    def setUp(self):
        self.data = {
            "email": "new@gmail.com",
            "name": "New User",
            "password": PASSWORD,
            "password2": PASSWORD,
        }

    def test_validate_returns_attrs_when_check_password_passes(self):
        with patch("accounts.serializers._check_password") as mock_check:
            result = UserRegistrationSerializer().validate(dict(self.data))
        self.assertEqual(result, self.data)
        mock_check.assert_called_once_with(
            PASSWORD, PASSWORD, old_password=None, user=None, new_password=None
        )

    def test_validate_raises_same_error_when_check_password_raises(self):
        error = serializers.ValidationError({"message": "boom"})
        with patch("accounts.serializers._check_password", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                UserRegistrationSerializer().validate(dict(self.data))
        self.assertEqual(ctx.exception.detail, {"message": "boom"})

    def test_create_does_not_pass_password2_to_create_user(self):
        with patch.object(User.objects, "create_user") as mock_create:
            UserRegistrationSerializer().create(dict(self.data))
        mock_create.assert_called_once_with(
            email="new@gmail.com", name="New User", password=PASSWORD
        )

    def test_create_does_not_store_password2(self):
        serializer = UserRegistrationSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        self.assertFalse(hasattr(user, "password2"))

    def test_create_stores_hashed_password(self):
        serializer = UserRegistrationSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        user.refresh_from_db()
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_output_excludes_password_and_password2(self):
        serializer = UserRegistrationSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.assertNotIn("password", serializer.data)
        self.assertNotIn("password2", serializer.data)
        self.assertEqual(set(serializer.data.keys()), {"id", "email", "name", "is_verified"})

    def test_is_verified_and_id_cannot_be_set_from_input(self):
        data = dict(self.data, is_verified=True, id=99999)
        serializer = UserRegistrationSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        self.assertFalse(user.is_verified)
        self.assertNotEqual(user.pk, 99999)


class ChangeEmailSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=False)
        cls.other_user = make_user(email="taken@gmail.com", name="Taken", verified=True)

    def setUp(self):
        self.token = make_signed_token(self.user)

    def test_validate_raises_same_error_when_get_pending_user_raises(self):
        error = serializers.ValidationError(DEFAULT_MESSAGE)
        with patch("accounts.serializers.get_pending_user_from_token", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                ChangeEmailSerializer().validate({"token": "t", "email": "new@gmail.com"})
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_validate_raises_same_error_when_ensure_new_email_raises(self):
        error = serializers.ValidationError({"message": "boom"})
        with patch("accounts.serializers.ensure_new_email", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                ChangeEmailSerializer().validate({"token": self.token, "email": "new@gmail.com"})
        self.assertEqual(ctx.exception.detail, {"message": "boom"})

    def test_validate_sets_user_in_attrs(self):
        result = ChangeEmailSerializer().validate({"token": self.token, "email": "new@gmail.com"})
        self.assertEqual(result["user"], self.user)

    def test_validate_lowercases_email(self):
        result = ChangeEmailSerializer().validate({"token": self.token, "email": "NeW@Gmail.COM"})
        self.assertEqual(result["email"], "new@gmail.com")

    def test_validate_returns_attrs_when_no_errors(self):
        with patch("accounts.serializers.get_pending_user_from_token", return_value=self.user), \
                patch("accounts.serializers.ensure_new_email"):
            attrs = {"token": "t", "email": "New@Gmail.com"}
            result = ChangeEmailSerializer().validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(result["email"], "new@gmail.com")
        self.assertEqual(result["user"], self.user)

    def test_save_updates_and_persists_normalised_email(self):
        serializer = ChangeEmailSerializer(data={"token": self.token, "email": "New@Gmail.com"})
        serializer.is_valid(raise_exception=True)
        returned = serializer.save()
        self.assertEqual(returned.email, "new@gmail.com")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@gmail.com")

    def test_save_changes_only_email_field(self):
        serializer = ChangeEmailSerializer(data={"token": self.token, "email": "new@gmail.com"})
        serializer.is_valid(raise_exception=True)
        serializer.validated_data["user"].name = "Not Saved"
        serializer.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@gmail.com")
        self.assertEqual(self.user.name, "Requester")

    def test_save_calls_user_save_with_update_fields_email(self):
        serializer = ChangeEmailSerializer(data={"token": self.token, "email": "new@gmail.com"})
        serializer.is_valid(raise_exception=True)
        with patch.object(User, "save") as mock_save:
            serializer.save()
        mock_save.assert_called_once_with(update_fields=["email"])

    def test_token_not_in_serialized_output(self):
        serializer = ChangeEmailSerializer(data={"token": self.token, "email": "new@gmail.com"})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.assertNotIn("token", serializer.data)
        self.assertIn("email", serializer.data)


class VerifyEmailSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=False, otp="123456", otp_created_at=timezone.now())

    def setUp(self):
        self.attrs = {"email": self.user.email, "otp": "123456"}

    def test_validate_raises_same_error_when_get_registered_user_raises(self):
        error = serializers.ValidationError(DEFAULT_MESSAGE)
        with patch("accounts.serializers.get_registered_user", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                VerifyEmailSerializer().validate(dict(self.attrs))
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_validate_raises_same_error_when_validate_otp_raises(self):
        error = serializers.ValidationError({"message": "Invalid OTP."})
        with patch("accounts.serializers.validate_otp", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                VerifyEmailSerializer().validate(dict(self.attrs))
        self.assertEqual(ctx.exception.detail, {"message": "Invalid OTP."})

    def test_validate_sets_user_and_returns_attrs(self):
        result = VerifyEmailSerializer().validate(dict(self.attrs))
        self.assertEqual(result["user"], self.user)
        self.assertEqual(result["email"], self.user.email)
        self.assertEqual(result["otp"], "123456")

    def test_save_sets_verified_and_clears_otp_fields(self):
        serializer = VerifyEmailSerializer(data=self.attrs)
        serializer.is_valid(raise_exception=True)
        returned = serializer.save()
        self.assertTrue(returned.is_verified)
        self.assertIsNone(returned.otp)
        self.assertIsNone(returned.otp_created_at)

    def test_save_persists_changes_and_returns_user(self):
        serializer = VerifyEmailSerializer(data=self.attrs)
        serializer.is_valid(raise_exception=True)
        returned = serializer.save()
        self.assertEqual(returned.pk, self.user.pk)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_verified)
        self.assertIsNone(self.user.otp)
        self.assertIsNone(self.user.otp_created_at)


class ResendOTPSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=False)

    def test_validate_raises_same_error_when_get_pending_user_raises(self):
        error = serializers.ValidationError(DEFAULT_MESSAGE)
        with patch("accounts.serializers.get_pending_user_from_token", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                ResendOTPSerializer().validate({"token": "t"})
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_validate_sets_user_and_returns_attrs(self):
        token = make_signed_token(self.user)
        attrs = {"token": token}
        result = ResendOTPSerializer().validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(result["user"], self.user)


class UserLoginSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.verified = make_user(email="verified@gmail.com", name="Verified", verified=True)
        cls.unverified = make_user(email="unverified@gmail.com", name="Unverified", verified=False)

    def setUp(self):
        self.request = RequestFactory().post("/login/")

    def test_raises_authentication_failed_when_credentials_wrong(self):
        with patch("accounts.serializers.authenticate", return_value=None):
            with self.assertRaises(AuthenticationFailed) as ctx:
                UserLoginSerializer().validate({"email": "x@gmail.com", "password": "bad"})
        self.assertEqual(
            ctx.exception.detail,
            {"message": "Email or password doesn't match. Please try again."},
        )

    def test_raises_permission_denied_when_user_unverified(self):
        with patch("accounts.serializers.authenticate", return_value=self.unverified):
            with self.assertRaises(PermissionDenied) as ctx:
                UserLoginSerializer().validate(
                    {"email": self.unverified.email, "password": PASSWORD}
                )
        self.assertEqual(
            ctx.exception.detail,
            {"message": "Please verify your email address before logging in."},
        )

    def test_wrong_password_for_unverified_user_raises_authentication_failed(self):
        serializer = UserLoginSerializer(context={"request": self.request})
        with self.assertRaises(AuthenticationFailed):
            serializer.validate({"email": self.unverified.email, "password": WRONG_PASSWORD})

    def test_returns_attrs_with_user_for_verified_user(self):
        with patch("accounts.serializers.authenticate", return_value=self.verified):
            attrs = {"email": self.verified.email, "password": PASSWORD}
            result = UserLoginSerializer().validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(result["user"], self.verified)

    def test_request_from_context_passed_to_authenticate(self):
        serializer = UserLoginSerializer(context={"request": self.request})
        with patch("accounts.serializers.authenticate", return_value=self.verified) as mock_auth:
            serializer.validate({"email": self.verified.email, "password": PASSWORD})
        mock_auth.assert_called_once_with(
            request=self.request, email=self.verified.email, password=PASSWORD
        )

    def test_get_tokens_returns_strings_belonging_to_user(self):
        tokens = UserLoginSerializer().get_tokens({"user": self.verified})
        self.assertIsInstance(tokens["access"], str)
        self.assertIsInstance(tokens["refresh"], str)
        access = AccessToken(tokens["access"])
        refresh = RefreshToken(tokens["refresh"])
        self.assertEqual(str(access["user_id"]), str(self.verified.pk))
        self.assertEqual(str(refresh["user_id"]), str(self.verified.pk))

    def test_output_includes_tokens_and_excludes_password(self):
        serializer = UserLoginSerializer(
            data={"email": self.verified.email, "password": PASSWORD},
            context={"request": self.request},
        )
        with patch("accounts.serializers.authenticate", return_value=self.verified):
            serializer.is_valid(raise_exception=True)
        self.assertIn("tokens", serializer.data)
        self.assertIn("access", serializer.data["tokens"])
        self.assertIn("refresh", serializer.data["tokens"])
        self.assertNotIn("password", serializer.data)


class UserNameSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def test_output_contains_only_name(self):
        self.assertEqual(UserNameSerializer(self.user).data, {"name": self.user.name})

    def test_cannot_be_used_to_update_user(self):
        serializer = UserNameSerializer(self.user, data={"name": "Changed"})
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data, {})
        serializer.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.name, "Requester")


class UserProfileSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def test_output_contains_only_email_name_and_role(self):
        data = UserProfileSerializer(self.user).data
        self.assertEqual(set(data.keys()), {"email", "name", "role"})
        self.assertEqual(data["email"], self.user.email)
        self.assertEqual(data["name"], self.user.name)
        self.assertEqual(data["role"], self.user.role)

    def test_cannot_be_used_to_update_any_field(self):
        original_role = self.user.role
        serializer = UserProfileSerializer(
            self.user,
            data={"email": "changed@gmail.com", "name": "Changed", "role": "changed-role"},
        )
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data, {})
        serializer.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "requester@gmail.com")
        self.assertEqual(self.user.name, "Requester")
        self.assertEqual(self.user.role, original_role)


@override_settings(AUTH_PASSWORD_VALIDATORS=VALIDATORS)
class UserChangePasswordSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def setUp(self):
        self.data = {
            "old_password": PASSWORD,
            "password": NEW_PASSWORD,
            "password2": NEW_PASSWORD,
        }

    def serializer(self, **overrides):
        return UserChangePasswordSerializer(
            data=dict(self.data, **overrides), context={"user": self.user}
        )

    def test_validate_raises_when_old_password_incorrect(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            self.serializer(old_password=WRONG_PASSWORD).validate(
                dict(self.data, old_password=WRONG_PASSWORD)
            )
        self.assertEqual(ctx.exception.detail, {"message": "Old password is incorrect."})

    def test_validate_raises_when_new_password_equals_old(self):
        attrs = {"old_password": PASSWORD, "password": PASSWORD, "password2": PASSWORD}
        with self.assertRaises(serializers.ValidationError) as ctx:
            self.serializer().validate(attrs)
        self.assertEqual(
            ctx.exception.detail,
            {"message": "New password must be different from the old password."},
        )

    def test_validate_raises_when_passwords_do_not_match(self):
        attrs = dict(self.data, password2=NEW_PASSWORD + "x")
        with self.assertRaises(serializers.ValidationError) as ctx:
            self.serializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, {"message": "Passwords don't match."})

    def test_validate_raises_when_new_password_fails_django_validation(self):
        attrs = dict(self.data, password="123", password2="123")
        with self.assertRaises(serializers.ValidationError) as ctx:
            self.serializer().validate(attrs)
        self.assertIn("message", ctx.exception.detail)
        self.assertIsInstance(ctx.exception.detail["message"], list)

    def test_validate_returns_attrs_when_valid(self):
        attrs = dict(self.data)
        result = self.serializer().validate(attrs)
        self.assertIs(result, attrs)

    def test_save_stores_hashed_password_and_persists(self):
        serializer = self.serializer()
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.password, NEW_PASSWORD)
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertFalse(self.user.check_password(PASSWORD))

    def test_save_returns_user(self):
        serializer = self.serializer()
        serializer.is_valid(raise_exception=True)
        self.assertIs(serializer.save(), self.user)

    def test_output_excludes_all_password_fields(self):
        serializer = self.serializer()
        serializer.is_valid(raise_exception=True)
        for field in ("old_password", "password", "password2"):
            self.assertNotIn(field, serializer.data)


class UserLogoutSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)

    def setUp(self):
        self.refresh = RefreshToken.for_user(self.user)

    def test_validate_stores_token_and_returns_attrs(self):
        serializer = UserLogoutSerializer()
        attrs = {"refresh": "some-token"}
        result = serializer.validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(serializer.token, "some-token")

    def test_save_blacklists_valid_refresh_token(self):
        serializer = UserLogoutSerializer(data={"refresh": str(self.refresh)})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.assertTrue(BlacklistedToken.objects.filter(token__jti=self.refresh["jti"]).exists())

    def assert_save_raises_invalid_token(self, token):
        serializer = UserLogoutSerializer(data={"refresh": token})
        serializer.is_valid(raise_exception=True)
        with self.assertRaises(serializers.ValidationError) as ctx:
            serializer.save()
        self.assertEqual(ctx.exception.detail, {"message": "Invalid or expired token."})

    def test_save_raises_for_malformed_token(self):
        self.assert_save_raises_invalid_token("not-a-real-token")

    def test_save_raises_for_expired_token(self):
        self.refresh.set_exp(lifetime=-timedelta(days=1))
        self.assert_save_raises_invalid_token(str(self.refresh))

    def test_save_raises_for_already_blacklisted_token(self):
        self.refresh.blacklist()
        self.assert_save_raises_invalid_token(str(self.refresh))

    def test_save_raises_when_access_token_passed(self):
        self.assert_save_raises_invalid_token(str(self.refresh.access_token))


class ForgotPasswordSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.verified = make_user(email="verified@gmail.com", name="Verified", verified=True)
        cls.unverified = make_user(email="unverified@gmail.com", name="Unverified", verified=False)

    def test_validate_raises_when_email_unregistered(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            ForgotPasswordSerializer().validate({"email": "ghost@gmail.com"})
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_validate_raises_when_user_unverified(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            ForgotPasswordSerializer().validate({"email": self.unverified.email})
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_unregistered_and_unverified_errors_are_identical(self):
        with self.assertRaises(serializers.ValidationError) as unregistered:
            ForgotPasswordSerializer().validate({"email": "ghost@gmail.com"})
        with self.assertRaises(serializers.ValidationError) as unverified:
            ForgotPasswordSerializer().validate({"email": self.unverified.email})
        self.assertEqual(unregistered.exception.detail, unverified.exception.detail)

    def test_validate_sets_user_and_returns_attrs_for_verified_user(self):
        attrs = {"email": self.verified.email}
        result = ForgotPasswordSerializer().validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(result["user"], self.verified)

    def test_lookup_is_case_insensitive(self):
        result = ForgotPasswordSerializer().validate({"email": self.verified.email.upper()})
        self.assertEqual(result["user"], self.verified)


@override_settings(AUTH_PASSWORD_VALIDATORS=VALIDATORS)
class ResetPasswordSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)
        cls.unverified = make_user(email="unverified@gmail.com", name="Unverified", verified=False)

    def setUp(self):
        self.uid = make_uid(self.user)
        self.token = reset_link_token.make_token(self.user)
        self.data = {
            "uid": self.uid,
            "token": self.token,
            "password": NEW_PASSWORD,
            "password2": NEW_PASSWORD,
        }

    def test_validate_raises_when_reset_link_invalid(self):
        attrs = dict(self.data, token="wrong-token")
        with self.assertRaises(serializers.ValidationError) as ctx:
            ResetPasswordSerializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_validate_raises_when_user_unverified(self):
        attrs = dict(
            self.data,
            uid=make_uid(self.unverified),
            token=reset_link_token.make_token(self.unverified),
        )
        with self.assertRaises(serializers.ValidationError) as ctx:
            ResetPasswordSerializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_validate_raises_when_passwords_do_not_match(self):
        attrs = dict(self.data, password2=NEW_PASSWORD + "x")
        with self.assertRaises(serializers.ValidationError) as ctx:
            ResetPasswordSerializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, {"message": "Passwords don't match."})

    def test_validate_raises_when_password_fails_django_validation(self):
        attrs = dict(self.data, password="123", password2="123")
        with self.assertRaises(serializers.ValidationError) as ctx:
            ResetPasswordSerializer().validate(attrs)
        self.assertIsInstance(ctx.exception.detail["message"], list)

    def test_validate_raises_when_new_password_equals_current(self):
        attrs = dict(self.data, password=PASSWORD, password2=PASSWORD)
        with self.assertRaises(serializers.ValidationError) as ctx:
            ResetPasswordSerializer().validate(attrs)
        self.assertEqual(
            ctx.exception.detail,
            {"message": "New password cannot be the old password."},
        )

    def test_invalid_link_takes_precedence_over_password_errors(self):
        attrs = dict(self.data, token="wrong-token", password="123", password2="456")
        with self.assertRaises(serializers.ValidationError) as ctx:
            ResetPasswordSerializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_validate_sets_user_and_returns_attrs_when_valid(self):
        attrs = dict(self.data)
        result = ResetPasswordSerializer().validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(result["user"], self.user)

    def test_save_stores_hashed_password_and_persists(self):
        serializer = ResetPasswordSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.password, NEW_PASSWORD)
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    def test_save_returns_user(self):
        serializer = ResetPasswordSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        returned = serializer.save()
        self.assertEqual(returned.pk, self.user.pk)

    def test_same_token_rejected_after_save(self):
        serializer = ResetPasswordSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        second = ResetPasswordSerializer(
            data=dict(self.data, password="!AnotherPass4321", password2="!AnotherPass4321")
        )
        self.assertFalse(second.is_valid())

    def test_output_excludes_password_and_password2(self):
        serializer = ResetPasswordSerializer(data=self.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.assertNotIn("password", serializer.data)
        self.assertNotIn("password2", serializer.data)


class ValidateResetTokenSerializerTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user(verified=True)
        cls.unverified = make_user(email="unverified@gmail.com", name="Unverified", verified=False)

    def setUp(self):
        self.uid = make_uid(self.user)
        self.token = reset_link_token.make_token(self.user)

    def test_validate_raises_same_error_when_validate_reset_link_token_raises(self):
        error = serializers.ValidationError("Invalid or expired reset link")
        with patch("accounts.serializers.validate_reset_link_token", side_effect=error):
            with self.assertRaises(serializers.ValidationError) as ctx:
                ValidateResetTokenSerializer().validate({"uid": self.uid, "token": self.token})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_validate_raises_when_link_invalid(self):
        with self.assertRaises(serializers.ValidationError) as ctx:
            ValidateResetTokenSerializer().validate({"uid": self.uid, "token": "wrong-token"})
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_validate_raises_when_user_unverified(self):
        attrs = {
            "uid": make_uid(self.unverified),
            "token": reset_link_token.make_token(self.unverified),
        }
        with self.assertRaises(serializers.ValidationError) as ctx:
            ValidateResetTokenSerializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, DEFAULT_MESSAGE)

    def test_invalid_link_takes_precedence_over_unverified_check(self):
        attrs = {"uid": make_uid(self.unverified), "token": "wrong-token"}
        with self.assertRaises(serializers.ValidationError) as ctx:
            ValidateResetTokenSerializer().validate(attrs)
        self.assertEqual(ctx.exception.detail, INVALID_LINK)

    def test_validate_sets_user_and_returns_attrs_for_valid_link(self):
        attrs = {"uid": self.uid, "token": self.token}
        result = ValidateResetTokenSerializer().validate(attrs)
        self.assertIs(result, attrs)
        self.assertEqual(result["user"], self.user)

    def test_token_still_valid_after_validate(self):
        ValidateResetTokenSerializer().validate({"uid": self.uid, "token": self.token})
        self.assertTrue(reset_link_token.check_token(self.user, self.token))