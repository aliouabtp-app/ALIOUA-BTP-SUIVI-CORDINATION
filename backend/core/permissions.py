from django.contrib.auth.models import Group
from django.db.models import Q
from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.exceptions import PermissionDenied

PROJECT_GROUP_PREFIX = "abtp-project-"


def project_group_name(project_id):
    return f"{PROJECT_GROUP_PREFIX}{project_id}"


def accessible_project_ids(user):
    """المشروع الأقدم هو المشروع الحالي؛ المشاريع اللاحقة تتطلب عضوية صريحة."""
    from .models import Project

    if user.is_superuser or user.role == "ADMIN":
        return None  # None تعني جميع المشاريع.
    assigned = list(
        Group.objects.filter(name__startswith=PROJECT_GROUP_PREFIX,
                             user=user)
        .values_list("name", flat=True)
    )
    ids = [name[len(PROJECT_GROUP_PREFIX):] for name in assigned]
    current_id = Project.objects.order_by("created_at", "id").values_list("id", flat=True).first()
    if current_id:
        ids.append(str(current_id))
    return ids


def scope_to_user_projects(queryset, user, lookup):
    ids = accessible_project_ids(user)
    if ids is None:
        return queryset
    if not ids:
        return queryset.none()
    return queryset.filter(**{f"{lookup}__in": ids})


def related_project_id(obj):
    """استخراج المشروع من أي عنصر في شجرة المشروع أو من صورة مرتبطة به."""
    if obj is None:
        return None
    if hasattr(obj, "project_id") and obj.__class__.__name__ == "Project":
        return str(obj.pk)
    if getattr(obj, "project_id", None):
        return str(obj.project_id)
    for attr in ("building", "level", "space", "issue", "task"):
        related = getattr(obj, attr, None)
        if related is not None:
            value = related_project_id(related)
            if value:
                return value
    return None


def assert_related_objects_accessible(user, validated_data, instance=None):
    ids = accessible_project_ids(user)
    if ids is None:
        return
    if instance is not None:
        for field in ("project", "building", "level", "space", "issue", "task", "drawing"):
            value = validated_data.get(field, getattr(instance, field, None))
            project_id = related_project_id(value)
            if project_id and project_id not in ids:
                raise PermissionDenied("لا يمكنك إنشاء أو ربط بيانات بمشروع غير معيّن لك.")
    else:
        for field in ("project", "building", "level", "space", "issue", "task", "drawing"):
            value = validated_data.get(field)
            project_id = related_project_id(value)
            if project_id and project_id not in ids:
                raise PermissionDenied("لا يمكنك إنشاء أو ربط بيانات بمشروع غير معيّن لك.")


class RolePermission(BasePermission):
    message = "ليست لديك الصلاحية اللازمة."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.is_superuser or user.role == "ADMIN":
            return True
        if request.method in SAFE_METHODS:
            return True
        if request.method == "DELETE":
            return user.role in getattr(view, "delete_roles", {"ADMIN", "MANAGER"})
        return user.role in getattr(view, "write_roles", set())

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class AdminOnlyPermission(BasePermission):
    message = "هذه العملية متاحة لمدير النظام فقط."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_active and (u.is_superuser or u.role == "ADMIN"))

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)
