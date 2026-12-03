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
        user.role = 'manager'
        user.save(using=self._db) 
        return user 
 

 

class User(AbstractBaseUser): 

    class Role(models.TextChoices):
        ADMIN = "manager", "Manager"
        STAFF = "staff", "Staff"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)
    email = models.EmailField(verbose_name="Email", max_length=300, unique=True, error_messages={
        "unique": "Something went wrong. Try again later.",
    },) 
    name = models.CharField(verbose_name="Name", max_length=200) 
    is_verified = models.BooleanField(default=False) 
    otp = models.CharField(max_length=6, blank=True, null=True) 
    otp_created_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True) 
    created_at = models.DateTimeField(auto_now_add=True) 
    updated_at = models.DateTimeField(auto_now=True) 
 
    objects = UserManager() 
 
    USERNAME_FIELD = "email" 
    REQUIRED_FIELDS = ["name"]
 
    def __str__(self): 
        return self.email 
 
    def has_perm(self, perm, obj=None): 
        return self.role == self.Role.ADMIN
 
    def has_module_perms(self, app_label): 
        return True 
    
    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN
    
    @property 
    def is_staff(self): 
        return self.role == self.Role.ADMIN

    @property 
    def is_superuser(self): 
        return self.role == self.Role.ADMIN
 