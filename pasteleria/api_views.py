from rest_framework import generics, mixins
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response

from .models import Encargos, Linea, Producto
from .serializers import (
    EncargoSerializer,
    LineaSerializer,
    ProductoSerializer,
    ProductoUpdateSerializer,
)


class ProductoDetailPermission(BasePermission):
    """Lectura abierta (filtrada por queryset); PATCH solo para staff; DELETE llega a 405."""

    def has_permission(self, request, view):
        if request.method in ('GET', 'HEAD', 'OPTIONS', 'DELETE'):
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class LineaListAPIView(generics.ListAPIView):
    """Lista pública de líneas de productos."""

    queryset = Linea.objects.order_by('nombre')
    serializer_class = LineaSerializer
    permission_classes = [AllowAny]


class ProductoListAPIView(generics.ListAPIView):
    """Lista de productos: el público ve disponibles; staff autenticado ve todos."""

    serializer_class = ProductoSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        if self.request.user and self.request.user.is_authenticated and self.request.user.is_staff:
            queryset = Producto.objects.all()
        else:
            queryset = Producto.objects.filter(disponibleparaventa=True)

        queryset = queryset.select_related('Linea')
        linea_id = self.request.query_params.get('linea', '').strip()
        buscar = self.request.query_params.get('buscar', '').strip()

        if linea_id:
            if linea_id.isdecimal():
                queryset = queryset.filter(Linea_id=int(linea_id))
            else:
                return queryset.none()

        if buscar:
            queryset = queryset.filter(nombre__icontains=buscar)

        return queryset.order_by('nombre')


class ProductoDetailAPIView(
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    generics.GenericAPIView,
):
    """Detalle de producto (público: solo disponibles; staff: todos) y PATCH exclusivo para staff."""

    http_method_names = ['get', 'patch', 'head', 'options']
    permission_classes = [ProductoDetailPermission]

    def get_queryset(self):
        queryset = Producto.objects.select_related('Linea')
        if self.request.user and self.request.user.is_authenticated and self.request.user.is_staff:
            return queryset
        return queryset.filter(disponibleparaventa=True)

    def get_serializer_class(self):
        if self.request.method == 'PATCH':
            return ProductoUpdateSerializer
        return ProductoSerializer

    def get(self, request, *args, **kwargs):
        return self.retrieve(request, *args, **kwargs)

    def patch(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(
            ProductoSerializer(instance, context=self.get_serializer_context()).data
        )


class EncargoListCreateAPIView(generics.ListCreateAPIView):
    """Lista los encargos del usuario autenticado y permite crear uno nuevo."""

    serializer_class = EncargoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Encargos.objects
            .filter(usuario=self.request.user)
            .select_related('producto')
            .order_by('-fecha_hora', '-pk')
        )


class EncargoDetailAPIView(generics.RetrieveAPIView):
    """Detalle de un encargo propio; uno ajeno responde 404. No permite editar ni eliminar (405)."""

    serializer_class = EncargoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Encargos.objects.filter(usuario=self.request.user).select_related('producto')
