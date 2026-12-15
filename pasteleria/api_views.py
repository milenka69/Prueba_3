from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Linea, Producto
from .serializers import LineaSerializer, ProductoSerializer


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
