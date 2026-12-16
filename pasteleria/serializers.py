from rest_framework import serializers
from django.utils import timezone
from django.db import transaction
from .models import Linea, Producto, Encargos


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
            'disponibleparaventa',
            'imagen',
        ]

    def get_agotado(self, obj):
        return obj.stock <= 0


class ProductoUpdateSerializer(serializers.ModelSerializer):
    """Serializador para que staff actualice precio, stock o disponibilidad."""

    class Meta:
        model = Producto
        fields = ['precio', 'stock', 'disponibleparaventa']

    def validate_precio(self, value):
        if value < 0:
            raise serializers.ValidationError('El precio no puede ser negativo.')
        return value

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError('El stock no puede ser negativo.')
        return value


class EncargoSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.CharField(source='producto.nombre', read_only=True)
    fecharetiro = serializers.DateField(input_formats=['iso-8601', '%d/%m/%Y'])

    class Meta:
        model = Encargos
        fields = [
            'id',
            'usuario',
            'producto',
            'producto_nombre',
            'unidadesApedir',
            'fecharetiro',
            'telefono',
            'nombre',
            'correo',
            'fechapedido',
            'fecha_hora',
            'total',
        ]
        read_only_fields = [
            'id',
            'usuario',
            'producto_nombre',
            'nombre',
            'correo',
            'fechapedido',
            'fecha_hora',
            'total',
        ]

    def validate_unidadesApedir(self, value):
        if value < 1 or value > 3:
            raise serializers.ValidationError('La cantidad debe estar entre 1 y 3 unidades.')
        return value

    def validate_fecharetiro(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError('La fecha de retiro no puede ser anterior al día de hoy.')
        return value

    def validate(self, attrs):
        producto = attrs.get('producto')
        cantidad = attrs.get('unidadesApedir')

        if producto is not None:
            if not producto.disponibleparaventa:
                raise serializers.ValidationError({'producto': 'Este producto no está disponible para la venta.'})

            if producto.stock <= 0:
                raise serializers.ValidationError({'producto': 'Este producto está agotado.'})

            if cantidad and cantidad > producto.stock:
                raise serializers.ValidationError({
                    'unidadesApedir': f'La cantidad solicitada excede el stock disponible ({producto.stock}).'
                })

        return attrs

    def create(self, validated_data):
        validated_data.pop('usuario', None)
        user = self.context['request'].user
        producto_id = validated_data['producto'].id
        cantidad = validated_data['unidadesApedir']

        with transaction.atomic():
            producto = Producto.objects.select_for_update().get(pk=producto_id)
            if not producto.disponibleparaventa or producto.stock <= 0:
                raise serializers.ValidationError({'producto': 'El producto ya no está disponible o se agotó.'})
            if cantidad > producto.stock:
                raise serializers.ValidationError({'unidadesApedir': 'No hay stock suficiente para completar el encargo.'})

            producto.stock -= cantidad
            producto.save()

            return Encargos.objects.create(
                usuario=user,
                nombre=user.get_full_name().strip() or user.username,
                correo=user.email,
                fechapedido=timezone.localdate(),
                total=producto.precio * cantidad,
                **validated_data,
            )
