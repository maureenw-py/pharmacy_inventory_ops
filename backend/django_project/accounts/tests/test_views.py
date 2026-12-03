from unittest.mock import patch
from rest_framework.test import APITestCase
from django.urls import reverse
from django.test import Client, TestCase
from accounts.models import User
from django.core import mail
from django.core.signing import BadSignature, TimestampSigner
from rest_framework import status

from accounts.views import send_otp
from accounts.emails import Util
from django.contrib.auth import get_user_model
from django.utils import timezone

from datetime import timedelta
from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import Throttled
from accounts.views import let_otp_cooldown
from accounts.serializers import UserNameSerializer, UserProfileSerializer

import re
from django.test import override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from accounts.views import send_reset_link, reset_link_token

User = get_user_model()

FIXED_NOW = timezone.now().replace(microsecond=0)

NEW_EMAIL = "newemail@gmail.com"
CHANGE_EMAIL_PAYLOAD = {
    "token": "randomTOKEN123",
    "email": NEW_EMAIL,
}

OLD_PASSWORD = "!OldPass123"
NEW_PASSWORD = "!NewPass123"
THROTTLE_LIMIT = 10


def timezone_now_patch(self, fixed_now=FIXED_NOW):
    patcher = patch("accounts.views.timezone.now", return_value=fixed_now)
    self.mock_now = patcher.start()
    self.addCleanup(patcher.stop)

VALID_REGISTRATION_VALUES = {
    "name": "James",
    "email": "jamesbond@gmail.com",
    "password": "!DOUBLE007",
    "password2": "!DOUBLE007",
}

VALID_VERIFY_EMAIL_VALUES = {
    "email": "emailtester@gmail.com",
    "otp": "007007",
}

def send_otp_patch(self):
    patcher = patch("accounts.views.send_otp")
    self.mock_send_otp = patcher.start()
    self.addCleanup(patcher.stop)
    self.mock_send_otp.return_value = 1


def create_verified_user(email="resetuser@gmail.com", password=OLD_PASSWORD):
    user = User.objects.create_user(email=email, name="Reset User", password=password)
    user.is_verified = True
    user.save()
    return user


def reset_credentials(user):
    return urlsafe_base64_encode(force_bytes(user.pk)), reset_link_token.make_token(user)


class UserRegistrationViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("register")
        self.payload = VALID_REGISTRATION_VALUES.copy()
        send_otp_patch(self)

    def test_user_registered_successfully(self):
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", response.data)
        user = User.objects.get(email=self.payload["email"])
        self.mock_send_otp.assert_called_once_with(user)

    def test_pending_user_token_contains_new_user_id(self):
        response = self.client.post(self.url, self.payload, format="json")
        user = User.objects.get(email=self.payload["email"])
        signer = TimestampSigner(salt="email-verification")
        self.assertEqual(signer.unsign(response.data["token"]), str(user.id))
        with self.assertRaises(BadSignature):
            TimestampSigner(salt="wrong-salt").unsign(response.data["token"])

    def test_returns_correct_error_behaviour_when_otp_email_fails_during_registration(self):
        self.mock_send_otp.return_value = 0
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.data["message"], "Failure sending email")
        self.assertNotIn("token", response.data)
        self.assertTrue(User.objects.filter(email=self.payload["email"]).exists())


    def test_invalid_data_does_not_send_otp_during_registration(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.mock_send_otp.assert_not_called()
        self.assertEqual(User.objects.count(), 0)

class SendOtpTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="otptester@gmail.com", name="Olivia", password="!SuperOlivia123")

    @patch("accounts.views.Util.send_email")
    def test_sets_and_saves_otp(self, mock_send_email):
        send_otp(self.user)
        self.user.refresh_from_db()
        self.assertEqual(len(self.user.otp), 6)
        self.assertTrue(self.user.otp.isdigit())
        self.assertIsNotNone(self.user.otp_created_at)

    @patch("accounts.views.Util.send_email", return_value=1)
    def test_sends_otp_to_user_and_returns_1(self, mock_send_email):
        result = send_otp(self.user)
        self.assertEqual(result, 1)
        self.assertEqual(mock_send_email.call_args.kwargs["to_email"], self.user.email)

class UtilSendEmailTests(TestCase):
    def test_sends_email(self):
        result = Util.send_email("Subject", "Body", "user@example.com")
        self.assertEqual(result, 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["user@example.com"])
        self.assertEqual(mail.outbox[0].subject, "Subject")
        self.assertEqual(mail.outbox[0].body, "Body")

class VerifyEmailViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("verify-email")
        self.payload = VALID_VERIFY_EMAIL_VALUES
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")
        self.user.otp = "007007"
        self.user.otp_created_at = timezone.now()
        self.user.save()

    def test_email_verified_successfully(self):
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.otp)
        self.assertIsNone(self.user.otp_created_at)
        self.assertTrue(self.user.is_verified)


class LetOtpCooldownTests(TestCase):

    def setUp(self):
        timezone_now_patch(self)
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")

    def test_no_cooldown_when_otp_never_created(self):
        self.user.otp_created_at = None
        self.assertIsNone(let_otp_cooldown(self.user))

    def test_raises_throttled_with_remaining_seconds(self):
        self.user.otp_created_at = FIXED_NOW - timedelta(seconds=30)
        with self.assertRaises(Throttled) as ctx:
            let_otp_cooldown(self.user)
        self.assertEqual(ctx.exception.wait, 30)

    def test_wait_is_rounded_up(self):
        self.user.otp_created_at = FIXED_NOW - timedelta(seconds=59.5)
        with self.assertRaises(Throttled) as ctx:
            let_otp_cooldown(self.user)
        self.assertEqual(ctx.exception.wait, 1)

    def test_no_cooldown_at_exactly_one_minute(self):
        self.user.otp_created_at = FIXED_NOW - timedelta(minutes=1)
        self.assertIsNone(let_otp_cooldown(self.user))

    def test_no_cooldown_after_one_minute(self):
        self.user.otp_created_at = FIXED_NOW - timedelta(minutes=5)
        self.assertIsNone(let_otp_cooldown(self.user))


class GetCsrfTokenTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.response = self.client.get(reverse("csrf-token"))

    def test_returns_message_cookie_and_cors_headers(self):
        self.assertEqual(self.response.status_code, 200)
        self.assertEqual(self.response.json(), {"message": "CSRF cookie set"})
        self.assertIn("csrftoken", self.response.cookies)
        self.assertEqual(self.response["Access-Control-Allow-Credentials"], "true")
        self.assertEqual(self.response["Access-Control-Allow-Origin"], settings.FRONTEND_URL)

    def test_csrf_token_works_on_post_route(self):
        csrf_token = self.response.cookies["csrftoken"].value
        post_response = self.client.post(
            reverse("name"),
            data={"name": "Auth"},
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertNotEqual(post_response.status_code, 403)


class ChangeEmailViewTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.url = reverse("change-email")
        send_otp_patch(self)
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")
        self.user.otp = "007007"
        self.user.otp_created_at = timezone.now() - timedelta(minutes=2)
        self.user.save()

        signer = TimestampSigner(salt="email-verification")
        self.token = signer.sign(str(self.user.id))

        self.payload = {
            "token": self.token, 
            "email": NEW_EMAIL,
        }

    def test_email_changed_and_otp_sent(self):
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "User email updated successfully and new OTP sent")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, NEW_EMAIL)
        self.mock_send_otp.assert_called_once_with(self.user)

    def test_returns_500_when_otp_email_fails(self):
        self.mock_send_otp.return_value = 0
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.data["message"], "Failure sending email")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, NEW_EMAIL)

    def test_cooldown_blocks_change_and_otp(self):
        self.user.otp_created_at = timezone.now()
        self.user.save()
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.mock_send_otp.assert_not_called()
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "emailtester@gmail.com")

    def test_invalid_data_does_not_send_otp(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.mock_send_otp.assert_not_called()


class ResendOTPViewTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.url = reverse("resend-otp")
        send_otp_patch(self)
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")
        self.user.otp = "007007"
        self.user.otp_created_at = timezone.now() - timedelta(minutes=2)
        self.user.save()

        signer = TimestampSigner(salt="email-verification")
        self.token = signer.sign(str(self.user.id))
        self.payload = {"token": self.token}

    def test_otp_resent_successfully(self):
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "OTP resent successfully")
        self.mock_send_otp.assert_called_once_with(self.user)

    def test_returns_500_when_otp_email_fails(self):
        self.mock_send_otp.return_value = 0
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.data["message"], "Failure sending email")

    def test_cooldown_blocks_resend(self):
        self.user.otp_created_at = timezone.now()
        self.user.save()
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", response.headers)
        self.mock_send_otp.assert_not_called()

    def test_invalid_data_does_not_send_otp(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.mock_send_otp.assert_not_called()


class UserLoginViewTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.url = reverse("login")
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")
        self.user.is_verified = True
        self.user.save()

    def test_valid_credentials_return_200_with_data(self):
        response = self.client.post(
            self.url, {"email": "emailtester@gmail.com", "password": "!SuperVerity123"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data)

    def test_invalid_credentials_return_400(self):
        response = self.client.post(
            self.url, {"email": "emailtester@gmail.com", "password": "wrong-password"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class UserNameViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("name")
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")
        self.other_user = User.objects.create_user(email="other@gmail.com", name="Otherperson", password="!SuperOther123")

    def test_returns_authenticated_users_name_data(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, UserNameSerializer(self.user).data)
        self.assertNotIn("Otherperson", str(response.data))

    def test_unauthenticated_request_rejected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class UserProfileViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("profile")
        self.user = User.objects.create_user(email="emailtester@gmail.com", name="Verity", password="!SuperVerity123")
        self.other_user = User.objects.create_user(email="other@gmail.com", name="Otherperson", password="!SuperOther123")

    def test_returns_authenticated_users_profile(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected = UserProfileSerializer(self.user, context={"request": response.wsgi_request}).data
        self.assertEqual(response.data, expected)
        self.assertNotIn("other@gmail.com", str(response.data))

    def test_unauthenticated_request_rejected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


@override_settings(FRONTEND_URL="https://frontend.example.com")
class SendResetLinkTests(TestCase):

    def setUp(self):
        self.user = create_verified_user()
        patcher = patch("accounts.views.Util.send_email")
        self.mock_send_email = patcher.start()
        self.addCleanup(patcher.stop)

    def test_link_contains_valid_uid_token_and_frontend_url(self):
        send_reset_link(self.user)

        content = self.mock_send_email.call_args.kwargs["content"]
        self.assertIn("https://frontend.example.com/reset-password?uid=", content)
        uid, token = re.search(r"uid=([\w-]+)&token=([\w-]+)", content).groups()
        self.assertEqual(urlsafe_base64_decode(uid).decode(), str(self.user.pk))
        self.assertTrue(reset_link_token.check_token(self.user, token))

    def test_sends_email_once_with_subject_and_recipient(self):
        send_reset_link(self.user)

        self.mock_send_email.assert_called_once()
        kwargs = self.mock_send_email.call_args.kwargs
        self.assertEqual(kwargs["subject"], "Reset Password")
        self.assertEqual(kwargs["to_email"], self.user.email)

    def test_returns_send_email_result(self):
        self.mock_send_email.return_value = 1
        self.assertEqual(send_reset_link(self.user), 1)
        self.mock_send_email.return_value = 0
        self.assertEqual(send_reset_link(self.user), 0)


class UserChangePasswordViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("change-password")
        self.user = create_verified_user()
        self.other_user = create_verified_user(email="otheruser@gmail.com")
        self.payload = {
            "old_password": OLD_PASSWORD,
            "password": NEW_PASSWORD,
            "password2": NEW_PASSWORD,
        }

    def test_unauthenticated_request_rejected(self):
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_password_changed_successfully(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "success", "message": "Password updated successfully"})
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    def test_wrong_old_password_leaves_password_unchanged(self):
        self.client.force_authenticate(self.user)
        self.payload["old_password"] = "!WrongOld123"
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD_PASSWORD))

    def test_only_requesting_users_password_changes(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, self.payload, format="json")

        self.other_user.refresh_from_db()
        self.assertTrue(self.other_user.check_password(OLD_PASSWORD))


class ForgotPasswordViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("forgot-password")
        self.user = create_verified_user()
        self.expected_body = {
            "status": "success",
            "message": "If the account exists, a reset link has been sent",
        }
        patcher = patch("accounts.views.send_reset_link")
        self.mock_send_reset_link = patcher.start()
        self.addCleanup(patcher.stop)
        self.mock_send_reset_link.return_value = 1

    def test_existing_user_receives_reset_link(self):
        response = self.client.post(self.url, {"email": self.user.email}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, self.expected_body)
        self.mock_send_reset_link.assert_called_once_with(self.user)

    def test_unregistered_email_returns_same_response_without_sending(self):
        response = self.client.post(self.url, {"email": "ghost@gmail.com"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, self.expected_body)
        self.mock_send_reset_link.assert_not_called()

    def test_unverified_user_returns_same_response_without_sending(self):
        unverified = User.objects.create_user(email="unverified@gmail.com", name="Unverified", password=OLD_PASSWORD)
        unverified.is_verified = False
        unverified.save()
        response = self.client.post(self.url, {"email": unverified.email}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, self.expected_body)
        self.mock_send_reset_link.assert_not_called()

    def test_missing_email_returns_same_response_without_sending(self):
        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, self.expected_body)
        self.mock_send_reset_link.assert_not_called()

    def test_malformed_email_returns_same_response_without_sending(self):
        response = self.client.post(self.url, {"email": "not-an-email"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, self.expected_body)
        self.mock_send_reset_link.assert_not_called()

    def test_email_failure_still_returns_success_and_logs_error(self):
        self.mock_send_reset_link.return_value = 0
        with patch("accounts.views.logger") as mock_logger:
            response = self.client.post(self.url, {"email": self.user.email}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, self.expected_body)
        mock_logger.error.assert_called_once()


class ResetPasswordViewTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.url = reverse("reset-password")
        self.user = create_verified_user()
        self.uid, self.token = reset_credentials(self.user)
        self.payload = {
            "uid": self.uid,
            "token": self.token,
            "password": NEW_PASSWORD,
            "password2": NEW_PASSWORD,
        }

    def tearDown(self):
        cache.clear()

    def test_password_reset_successfully(self):
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "success", "message": "Password reset successfully."})
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    def test_invalid_token_rejected_and_password_unchanged(self):
        self.payload["token"] = "invalid-token"
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD_PASSWORD))

    def test_invalid_uid_rejected(self):
        self.payload["uid"] = "invaliduid"
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD_PASSWORD))

    def test_token_cannot_be_reused(self):
        first = self.client.post(self.url, self.payload, format="json")
        self.payload["password"] = "!AnotherPass123"
        self.payload["password2"] = "!AnotherPass123"
        second = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    def test_requests_throttled_after_limit(self):
        self.payload["token"] = "invalid-token"
        for _ in range(THROTTLE_LIMIT):
            self.client.post(self.url, self.payload, format="json")
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class ValidateResetTokenViewTests(APITestCase):

    def setUp(self):
        cache.clear()
        self.url = reverse("validate-reset-token")
        self.user = create_verified_user()
        self.uid, self.token = reset_credentials(self.user)
        self.payload = {"uid": self.uid, "token": self.token}

    def tearDown(self):
        cache.clear()

    def test_valid_token_accepted(self):
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "success", "message": "Data validated successfully."})

    def test_invalid_token_rejected(self):
        self.payload["token"] = "invalid-token"
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_uid_rejected(self):
        self.payload["uid"] = "invaliduid"
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_validation_does_not_consume_token_or_change_password(self):
        first = self.client.post(self.url, self.payload, format="json")
        second = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD_PASSWORD))
        self.assertTrue(reset_link_token.check_token(self.user, self.token))

    def test_requests_throttled_after_limit(self):
        self.payload["token"] = "invalid-token"
        for _ in range(THROTTLE_LIMIT):
            self.client.post(self.url, self.payload, format="json")
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class UserLogoutViewTests(APITestCase):

    def setUp(self):
        self.url = reverse("logout")
        self.user = create_verified_user()
        self.refresh = RefreshToken.for_user(self.user)

    def test_unauthenticated_request_rejected(self):
        response = self.client.post(self.url, {"refresh": str(self.refresh)}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {"refresh": str(self.refresh)}, format="json")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(response.content)
        self.assertTrue(BlacklistedToken.objects.filter(token__jti=self.refresh["jti"]).exists())

    def test_missing_refresh_token_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_malformed_refresh_token_rejected(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {"refresh": "not.a.token"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["message"], "Invalid or expired token.")

    def test_already_blacklisted_token_rejected(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"refresh": str(self.refresh)}, format="json")
        response = self.client.post(self.url, {"refresh": str(self.refresh)}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
      