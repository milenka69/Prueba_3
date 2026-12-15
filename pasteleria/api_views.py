from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated

from .models import Linea, Producto, Encargos
from .serializers import LineaSerializer, ProductoSerializer, EncargoSerializer


class LineaListAPIView(generics.ListAPIView):
    """Lista pública de líneas de productos."""

    queryset = Linea.objects.order_by('nombre')
    serializer_class = LineaSerializer
    permission_classes = [AllowAny]


class ProductoListAPIView(generics.ListAPIView):
    """Lista pública de productos disponibles con filtros por línea y nombre."""

    serializer_class = ProductoSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Producto.objects.filter(disponibleparaventa=True).select_related('Linea')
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


class ProductoDetailAPIView(generics.RetrieveAPIView):
    """Detalle público de un producto disponible."""

    queryset = Producto.objects.filter(disponibleparaventa=True).select_related('Linea')
    serializer_class = ProductoSerializer
    permission_classes = [AllowAny]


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

     def perform_create(self, serializer):
         serializer.save(usuario=self.request.user)


class EncargoDetailAPIView(generics.RetrieveAPIView):
    """Detalle de un encargo propio; uno ajeno responde 404. No permite editar ni eliminar (405)."""

    serializer_class = EncargoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Encargos.objects.filter(usuario=self.request.user).select_related('producto')