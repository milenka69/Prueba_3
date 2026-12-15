from rest_framework import serializers

from .models import Linea, Producto


class LineaSerializer(serializers.ModelSerializer):
    """Serializador de lectura para líneas de productos."""

    class Meta:
        model = Linea
        fields = ['id', 'nombre']


class ProductoSerializer(serializers.ModelSerializer):
    """Serializador de lectura para productos disponibles en el catálogo."""

    linea = serializers.CharField(source='Linea.nombre', read_only=True)
    linea_id = serializers.IntegerField(source='Linea_id', read_only=True)
    agotado = serializers.SerializerMethodField()

    class Meta:
        model = Producto
        fields = [
            'id',
            'nombre',
            'descripcion',
            'linea',
            'linea_id',
            'porciones',
            'aptoceliacos',
            'precio',
            'stock',
            'agotado',
            'imagen',
        ]

    def get_agotado(self, obj):
        return obj.stock <= 0
