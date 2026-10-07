from django.utils import timezone # pyright: ignore[reportMissingModuleSource]

from rest_framework import serializers # pyright: ignore[reportMissingImports]

from . import __name__ as _unused
from decimal import Decimal

from ..models import (
    ReservaViajeProgramado,
    ViajeProgramado,
)


def obtener_foto_usuario(
    usuario,
    request=None,
):
    foto = getattr(
        usuario,
        "foto_perfil",
        None,
    )

    if not foto:
        return None

    try:
        url = foto.url
    except ValueError:
        return None

    if request:
        return request.build_absolute_uri(
            url
        )

    return url


class PublicarViajeProgramadoSerializer(
    serializers.Serializer
):
    origen_direccion = serializers.CharField(
        max_length=255,
    )

    origen_latitud = serializers.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    origen_longitud = serializers.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    destino_direccion = serializers.CharField(
        max_length=255,
    )

    destino_latitud = serializers.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    destino_longitud = serializers.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    fecha_salida = serializers.DateTimeField()

    asientos_totales = (
        serializers.IntegerField(
            min_value=1,
        )
    )

    precio_por_asiento = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )

    notas = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
    )

    def validate_fecha_salida(
        self,
        value,
    ):
        if value <= timezone.now():
            raise serializers.ValidationError(
                "La fecha de salida debe "
                "ser futura."
            )

        return value


class ReservarViajeProgramadoSerializer(
    serializers.Serializer
):
    cantidad_asientos = (
        serializers.IntegerField(
            min_value=1,
        )
    )


class CancelarSerializer(
    serializers.Serializer
):
    motivo = serializers.CharField(
        min_length=3,
        max_length=500,
    )


class PasajeroReservaSerializer(
    serializers.ModelSerializer
):
    nombre = serializers.SerializerMethodField()
    telefono = serializers.SerializerMethodField()
    foto_perfil_url = (
        serializers.SerializerMethodField()
    )

    class Meta:
        model = ReservaViajeProgramado

        fields = [
            "id",
            "nombre",
            "telefono",
            "foto_perfil_url",
            "cantidad_asientos",
            "precio_unitario",
            "monto_total",
            "estado",
            "fecha_reserva",
        ]

    def get_nombre(self, reserva):
        pasajero = reserva.pasajero
        usuario = pasajero.usuario

        nombre = (
            f"{getattr(usuario, 'first_name', '')} "
            f"{getattr(usuario, 'last_name', '')}"
        ).strip()

        return (
            nombre
            or getattr(
                usuario,
                "username",
                "Pasajero",
            )
        )

    def get_telefono(self, reserva):
        usuario = reserva.pasajero.usuario

        return (
            getattr(
                usuario,
                "phone",
                "",
            )
            or getattr(
                reserva.pasajero,
                "telefono",
                "",
            )
            or ""
        )

    def get_foto_perfil_url(
        self,
        reserva,
    ):
        request = self.context.get(
            "request"
        )

        return obtener_foto_usuario(
            reserva.pasajero.usuario,
            request,
        )


class ViajeProgramadoSerializer(
    serializers.ModelSerializer
):
    conductor = serializers.SerializerMethodField()
    vehiculo = serializers.SerializerMethodField()

    asientos_reservados = (
        serializers.IntegerField(
            read_only=True,
        )
    )

    class Meta:
        model = ViajeProgramado

        fields = [
            "id",
            "conductor",
            "vehiculo",
            "origen_direccion",
            "origen_latitud",
            "origen_longitud",
            "destino_direccion",
            "destino_latitud",
            "destino_longitud",
            "fecha_salida",
            "asientos_totales",
            "asientos_disponibles",
            "asientos_reservados",
            "precio_por_asiento",
            "estado",
            "notas",
            "motivo_cancelacion",
            "fecha_cancelacion",
            "fecha_inicio",
            "fecha_completado",
            "fecha_creacion",
        ]

    def get_conductor(self, viaje):
        conductor = viaje.conductor
        usuario = conductor.usuario

        request = self.context.get(
            "request"
        )

        nombre = (
            f"{conductor.nombre} "
            f"{conductor.apellido}"
        ).strip()

        return {
            "id": conductor.id,
            "nombre": nombre,
            "foto_perfil_url": (
                obtener_foto_usuario(
                    usuario,
                    request,
                )
            ),
        }

    def get_vehiculo(self, viaje):
        vehiculo = viaje.vehiculo

        tipo = getattr(
            vehiculo,
            "tipo_vehiculo",
            None,
        )

        return {
            "id": vehiculo.id,
            "placa": vehiculo.placa,
            "marca": vehiculo.marca,
            "modelo": vehiculo.modelo,
            "color": vehiculo.color,
            "tipo": (
                {
                    "id": tipo.id,
                    "codigo": tipo.codigo,
                    "nombre": tipo.nombre,
                }
                if tipo
                else None
            ),
        }


class ReservaViajeProgramadoSerializer(
    serializers.ModelSerializer
):
    viaje = ViajeProgramadoSerializer(
        read_only=True,
    )

    class Meta:
        model = ReservaViajeProgramado

        fields = [
            "id",
            "viaje",
            "cantidad_asientos",
            "precio_unitario",
            "monto_total",
            "estado",
            "motivo_cancelacion",
            "cancelado_por",
            "fecha_reserva",
            "fecha_cancelacion",
            "fecha_completado",
        ]