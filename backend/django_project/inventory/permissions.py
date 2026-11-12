from rest_framework import permissions

class RoleAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        role = getattr(user, "role", None)

        if request.method in permissions.SAFE_METHODS or request.method in ("PUT", "POST", "PATCH"):
            return role in ("staff", "admin")
        
        if request.method == "DELETE":
            return role == "admin"
        
        return False