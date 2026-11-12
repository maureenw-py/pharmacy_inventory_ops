from django.contrib.auth.models import BaseUserManager, AbstractBaseUser 
from django.db import models 


class UserManager(BaseUserManager): 

    def create_user(self, email, name, password=None, role="staff"): 
        if not email: 
            raise ValueError("Users must have an email address") 
 
        user = self.model(email=self.normalize_email(email), name=name, role=role) 
        user.set_password(password) 
        user.save(using=self._db) 
        return user 
 
    def create_superuser(self, email, name, password=None): 
 
        user = self.create_user(email, name, password) 
        user.is_verified=True
        user.is_staff = True 
        user.is_superuser = True 
        user.role = 'admin'
        user.save(using=self._db) 
        return user 
 

 

class User(AbstractBaseUser): 

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        STAFF = "staff", "Staff"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)
    email = models.EmailField(verbose_name="Email", max_length=300, unique=True) 
    name = models.CharField(verbose_name="Name", max_length=200) 
    is_verified = models.BooleanField(default=False) 
    otp = models.CharField(max_length=6, blank=True, null=True) 
    otp_created_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True) 
    is_admin = models.BooleanField(default=False) 
    created_at = models.DateTimeField(auto_now_add=True) 
    updated_at = models.DateTimeField(auto_now=True) 
 
    objects = UserManager() 
 
    USERNAME_FIELD = "email" 
    REQUIRED_FIELDS = ["name"]
 
    def __str__(self): 
        return self.email 
 
    def has_perm(self, perm, obj=None): 
        return self.is_admin 
 
    def has_module_perms(self, app_label): 
        return True 
 
    @property 
    def is_staff(self): 
        return self.is_admin 
 
    @is_staff.setter 
    def is_staff(self, value): 
        self.is_admin = value 
 
    @property 
    def is_superuser(self): 
        return self.is_admin 
 
    @is_superuser.setter 
    def is_superuser(self, value): 
        self.is_admin = value
