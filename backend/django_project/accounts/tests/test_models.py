from django.test import TestCase
from accounts.models import User
from django.db import IntegrityError
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone


class TestUserManager(TestCase):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = User.objects.create_user(email="johndoe@gmail.com", name="John", password="!SuperStrong123")
        cls.superuser = User.objects.create_superuser(email="jaydoe@gmail.com", name="Jay", password="!VeryStrong123")
    
    def setUp(self):
        self.user_data = {
        "email": "jane@gmail.com",
        "name": "Jane",
        "password": "!StrongPass123",
    }
        self.superuser_data = {
        "email": "jennydoe@gmail.com",
        "name": "Jenny",
        "password": "!StrongPass123",
    }
    
    def test_creates_user_with_correct_email_and_name(self):
        user = User.objects.get(email="johndoe@gmail.com")
        self.assertEqual(user.email, "johndoe@gmail.com")
        self.assertEqual(user.name, "John")

    def test_user_default_values(self):
        user = self.user
        self.assertEqual(user.role, User.Role.STAFF)
        self.assertFalse(user.is_verified)
        self.assertTrue(user.is_active)
        self.assertIsNone(user.otp)
        self.assertIsNone(user.otp_created_at)

    def test_user_password_stored_hashed(self):
        self.assertNotEqual(self.user.password, "!SuperStrong123")
        self.assertTrue(self.user.password.startswith("pbkdf2_sha256$"))

    def test_user_check_password_passes(self):
        self.assertTrue(self.user.check_password("!SuperStrong123"))
        self.assertFalse(self.user.check_password("WrongPass"))

    def test_user_no_password_unusable(self):
        data = self.user_data
        data.pop("password")
        user = User.objects.create_user(**data)
        self.assertFalse(user.has_usable_password())

    def test_user_email_domain_normalised(self):
        data = self.user_data
        data["email"] = "JohnDoe@GMAIL.COM"
        user = User.objects.create_user(**data)
        self.assertEqual(user.email, "JohnDoe@gmail.com")

    def test_missing_or_empty_user_email_raises_error(self):
        data = self.user_data
        for value in ("", None):
            with self.subTest(email=value):
                data["email"] = value
                with self.assertRaises(ValueError):
                    User.objects.create_user(**data)

    def test_create_user_with_manager_role(self):
        user = User.objects.create_user(**self.user_data, role="manager")
        self.assertEqual(user.role, "manager")

    def test_user_created_at_set_automatically(self):
        user = self.user
        self.assertIsNotNone(user.created_at)

    def test_user_updated_at_set_automatically(self):
        user = self.user
        self.assertIsNotNone(user.updated_at)

    def test_user_duplicate_email_fails(self):
        data = self.user_data
        data["email"] = "johndoe@gmail.com"
        with self.assertRaises(IntegrityError):
            User.objects.create_user(**data)
        

    def test_user_duplicate_email_after_normalisation_fails(self):
        data = self.user_data
        data["email"] = "johndoe@GMAIL.COM"
        with self.assertRaises(IntegrityError):
            User.objects.create_user(**data)

    def test_creates_superuser_with_correct_role(self):
        user = User.objects.create_superuser(**self.superuser_data)
        self.assertEqual(user.role, "manager")

    def test_superuser_default_values(self):
        superuser = self.superuser
        self.assertTrue(superuser.is_verified)
        self.assertTrue(superuser.is_active)
        self.assertIsNone(superuser.otp)
        self.assertIsNone(superuser.otp_created_at)

    def test_missing_or_empty_superuser_email_raises_error(self):
        data = self.superuser_data
        for value in ("", None):
            with self.subTest(email=value):
                data["email"] = value
                with self.assertRaises(ValueError):
                    User.objects.create_superuser(**data)


class TestUserModelProperties(TestCase):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.manager = User.objects.create_user(
            email="manager@gmail.com", name="Manager", password="!StrongPass123", role="manager"
        )
        cls.staff = User.objects.create_user(
            email="staff@gmail.com", name="Staff", password="!StrongPass123", role="staff"
        )

    def test_str_returns_email(self):
        self.assertEqual(str(self.staff), "staff@gmail.com")

    def test_is_admin_true_for_manager_and_false_for_staff(self):
        self.assertTrue(self.manager.is_admin)
        self.assertFalse(self.staff.is_admin)

    def test_is_staff_true_for_manager_and_false_for_staff(self):
        self.assertTrue(self.manager.is_staff)
        self.assertFalse(self.staff.is_staff)

    def test_is_superuser_true_for_manager_and_false_for_staff(self):
        self.assertTrue(self.manager.is_superuser)
        self.assertFalse(self.staff.is_superuser)

    def test_has_perm_true_for_manager_and_false_for_staff(self):
        self.assertTrue(self.manager.has_perm("any.perm"))
        self.assertFalse(self.staff.has_perm("any.perm"))

    def test_has_module_perms_returns_true_for_all_roles(self):
        self.assertTrue(self.manager.has_module_perms("accounts"))
        self.assertTrue(self.staff.has_module_perms("accounts"))

    def test_username_field_is_email(self):
        self.assertEqual(User.USERNAME_FIELD, "email")

    def test_required_fields_is_name_only(self):
        self.assertEqual(User.REQUIRED_FIELDS, ["name"])


class TestUserFieldValidation(TestCase):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.existing_user = User.objects.create_user(
            email="existing@gmail.com", name="Existing", password="!StrongPass123"
        )

    def build_user(self, **overrides):
        """Build an unsaved, otherwise valid user. Overrides replace default field values."""
        fields = {"email": "valid@gmail.com", "name": "Valid", "role": User.Role.STAFF}
        fields.update(overrides)
        user = User(**fields)
        user.set_password("!StrongPass123") 
        return user

    def test_valid_user_passes_full_clean(self):
        self.build_user().full_clean() 

    def test_invalid_email_format_is_rejected(self):
        for bad_email in ("not-an-email", "missing@domain", "@gmail.com", "spaces in@gmail.com"):
            with self.subTest(email=bad_email):
                with self.assertRaises(ValidationError) as cm:
                    self.build_user(email=bad_email).full_clean()
                self.assertIn("email", cm.exception.message_dict)

    def test_email_over_max_length_is_rejected(self):
        suffix = "@gmail.com"
        too_long = "a" * (301 - len(suffix)) + suffix
        self.assertEqual(len(too_long), 301)
        with self.assertRaises(ValidationError) as cm:
            self.build_user(email=too_long).full_clean()
        self.assertIn("email", cm.exception.message_dict)

    def test_name_over_max_length_is_rejected(self):
        with self.assertRaises(ValidationError) as cm:
            self.build_user(name="a" * 201).full_clean()
        self.assertIn("name", cm.exception.message_dict)

    def test_invalid_role_is_rejected(self):
        with self.assertRaises(ValidationError) as cm:
            self.build_user(role="intern").full_clean()
        self.assertIn("role", cm.exception.message_dict)

    def test_duplicate_email_returns_custom_error_message(self):
        with self.assertRaises(ValidationError) as cm:
            self.build_user(email=self.existing_user.email).full_clean()
        self.assertIn(
            "Something went wrong. Try again later.",
            cm.exception.message_dict["email"],
        )

    def test_create_user_accepts_empty_name_without_validation(self):
        # Accepted behaviour for now: create_user() does not validate. Only full_clean() does.
        # If validation is later added to create_user(), update this test.
        user = User.objects.create_user(email="noname@gmail.com", name="", password="!StrongPass123")
        self.assertEqual(user.name, "")

    def test_create_user_accepts_invalid_role_without_validation(self):
        # Accepted behaviour for now: create_user() does not validate. Only full_clean() does.
        # If validation is later added to create_user(), update this test.
        user = User.objects.create_user(
            email="badrole@gmail.com", name="Bad Role", password="!StrongPass123", role="intern"
        )
        self.assertEqual(user.role, "intern")

    def test_local_part_of_email_is_case_sensitive(self):
        # normalize_email only lowercases the domain, so the local part stays case-sensitive.
        first = User.objects.create_user(email="CaseTest@gmail.com", name="First", password="!StrongPass123")
        second = User.objects.create_user(email="casetest@gmail.com", name="Second", password="!StrongPass123")
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(User.objects.filter(email__iexact="casetest@gmail.com").count(), 2)


class TestUserUpdate(TestCase):

    OLD_PASSWORD = "!OldPass123"
    NEW_PASSWORD = "!NewPass456"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = User.objects.create_user(
            email="update@gmail.com", name="Original", password=cls.OLD_PASSWORD
        )
        cls.other_user = User.objects.create_user(
            email="other@gmail.com", name="Other", password="!StrongPass123"
        )

    def test_changed_name_persists(self):
        self.user.name = "Changed"
        self.user.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.name, "Changed")

    def test_changed_role_persists(self):
        self.user.role = User.Role.ADMIN
        self.user.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, "manager")

    def test_changed_email_persists(self):
        self.user.email = "newemail@gmail.com"
        self.user.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "newemail@gmail.com")

    def test_set_password_updates_password(self):
        self.user.set_password(self.NEW_PASSWORD)
        self.user.save()
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.NEW_PASSWORD))
        self.assertFalse(self.user.check_password(self.OLD_PASSWORD))

    def test_updating_verification_activity_and_otp_fields_persists(self):
        otp_time = timezone.now()
        self.user.is_verified = True
        self.user.is_active = False
        self.user.otp = "123456"
        self.user.otp_created_at = otp_time
        self.user.save()
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_verified)
        self.assertFalse(self.user.is_active)
        self.assertEqual(self.user.otp, "123456")
        self.assertEqual(self.user.otp_created_at, otp_time)

    def test_updated_at_changes_on_save_while_created_at_stays_the_same(self):
        original_created_at = self.user.created_at
        original_updated_at = self.user.updated_at
        self.user.name = "Changed"
        self.user.save()
        self.user.refresh_from_db()
        self.assertEqual(self.user.created_at, original_created_at)
        self.assertGreater(self.user.updated_at, original_updated_at)

    def test_updating_email_to_existing_email_fails(self):
        self.user.email = self.other_user.email
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.user.save()


class TestUserDeletion(TestCase):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = User.objects.create_user(
            email="delete@gmail.com", name="Delete Me", password="!StrongPass123"
        )
        cls.other_user = User.objects.create_user(
            email="keep@gmail.com", name="Keep Me", password="!StrongPass123"
        )

    def test_deleting_user_removes_them_from_database(self):
        pk = self.user.pk
        self.user.delete()
        self.assertFalse(User.objects.filter(pk=pk).exists())

    def test_deleting_nonexistent_user_raises_does_not_exist(self):
        with self.assertRaises(User.DoesNotExist):
            User.objects.get(pk=999999).delete()

    def test_deleting_one_user_does_not_affect_others(self):
        self.user.delete()
        self.assertTrue(User.objects.filter(pk=self.other_user.pk).exists())
        self.assertEqual(User.objects.count(), 1)

    # TODO: no other models reference User yet. When one does (e.g. inventory or sales records),
    # add tests here that confirm its on_delete behaviour (CASCADE, PROTECT, SET_NULL, etc.)
    # works as intended when a user is deleted.


class TestUserQuerying(TestCase):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.manager = User.objects.create_user(
            email="manager@gmail.com", name="Manager", password="!StrongPass123", role="manager"
        )
        cls.staff_one = User.objects.create_user(
            email="staff1@gmail.com", name="Staff One", password="!StrongPass123"
        )
        cls.staff_two = User.objects.create_user(
            email="staff2@gmail.com", name="Staff Two", password="!StrongPass123"
        )

    def test_get_by_email_returns_correct_user(self):
        user = User.objects.get(email="staff1@gmail.com")
        self.assertEqual(user, self.staff_one)

    def test_filtering_by_manager_role_returns_only_managers(self):
        self.assertCountEqual(User.objects.filter(role="manager"), [self.manager])

    def test_filtering_by_staff_role_returns_only_staff(self):
        self.assertCountEqual(
            User.objects.filter(role="staff"), [self.staff_one, self.staff_two]
        )

    def test_inactive_user_still_exists_in_database(self):
        self.staff_one.is_active = False
        self.staff_one.save()
        self.assertTrue(User.objects.filter(email="staff1@gmail.com").exists())
