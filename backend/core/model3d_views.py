import tempfile
from pathlib import Path
from django.core.files.base import ContentFile
from django.utils.text import slugify
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from .models import Level, Model3D, AuditLog
from .serializers import Model3DSerializer
from .permissions import RolePermission, scope_to_user_projects
from .dxf_to_3d import generate_glb_from_dxf


class DxfModelGenerateView(APIView):
    """تحويل DXF محلياً إلى GLB أولي دون أي API سحابي."""
    permission_classes = [IsAuthenticated, RolePermission]
    parser_classes = [MultiPartParser, FormParser]
    write_roles = {"ADMIN", "MANAGER", "ENGINEER"}

    def post(self, request):
        uploaded = request.FILES.get("file")
        if not uploaded:
            raise ValidationError({"file": "ارفع ملف DXF أولاً."})
        if uploaded.size > 20 * 1024 * 1024:
            raise ValidationError({"file": "الحد الأقصى لملف DXF هو 20 ميغابايت."})
        if not uploaded.name.lower().endswith(".dxf"):
            raise ValidationError({"file": "الصيغة المدعومة حالياً هي DXF فقط."})

        level_id = request.data.get("level")
        try:
            level = get_object_or_404(
                scope_to_user_projects(Level.objects.all(), request.user, "building__project_id"),
                pk=level_id,
            )
        except (ValueError, TypeError):
            raise ValidationError({"level": "اختر طابقاً صالحاً ضمن مشروع متاح لك."})

        title = str(request.data.get("title") or Path(uploaded.name).stem).strip()[:200]
        units = str(request.data.get("units") or "MM").upper()
        layer_name = str(request.data.get("layer_name") or "").strip()
        try:
            height = float(request.data.get("wall_height") or 3.0)
            thickness = float(request.data.get("wall_thickness") or 0.2)
        except (TypeError, ValueError):
            raise ValidationError({"wall_height": "أدخل ارتفاعاً وسماكة صالحين."})

        try:
            temp_path = None
            with tempfile.NamedTemporaryFile(suffix=".dxf", delete=False) as temp:
                for chunk in uploaded.chunks():
                    temp.write(chunk)
                temp.flush()
                temp_path = temp.name
            try:
                glb, wall_count, selected_layer = generate_glb_from_dxf(
                    temp_path, units=units, wall_height=height,
                    wall_thickness=thickness, layer_name=layer_name
                )
            finally:
                if temp_path:
                    Path(temp_path).unlink(missing_ok=True)
        except Exception as exc:
            raise ValidationError({"file": f"تعذر تحليل المخطط: {exc}"})

        safe_name = slugify(title) or "floor-model"
        selected_layer = selected_layer[:120]
        model = Model3D(
            level=level, title=title, source_filename=uploaded.name,
            source_layer=selected_layer, wall_count=wall_count, units=units,
            wall_height=height, wall_thickness=thickness, generated_by=request.user
        )
        model.file.save(f"{safe_name}.glb", ContentFile(glb), save=False)
        model.save()
        AuditLog.objects.create(
            user=request.user, action="CREATE", entity="Model3D",
            entity_id=str(model.pk),
            payload={"source": uploaded.name, "wall_count": wall_count, "units": units, "layer": selected_layer}
        )
        return Response(Model3DSerializer(model, context={"request": request}).data, status=status.HTTP_201_CREATED)
