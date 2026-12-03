from rest_framework import permissions

class RoleAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        role = getattr(user, "role", None)

        if request.method in permissions.SAFE_METHODS or request.method in ("PUT", "POST", "PATCH"):
            return role in ("staff", "manager")
        
        if request.method == "DELETE":
            return role == "manager"
        
        return False
    

class ManagerOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "role", None) == "manager"