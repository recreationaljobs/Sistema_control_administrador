import uuid

from django.db import models
from django.core.validators import MinValueValidator

from App_taxi.models import (
    Conductor,
    Vehiculo,
)

from apps.pasajeros.models import (
    Pasajero,
)


class ViajeProgramado(models.Model):
    ESTADO_PUBLICADO = "publicado"
    ESTADO_COMPLETO = "completo"
    ESTADO_EN_CURSO = "en_curso"
    ESTADO_COMPLETADO = "completado"
    ESTADO_CANCELADO = "cancelado"

    ESTADOS = [
        (
            ESTADO_PUBLICADO,
            "Publicado",
        ),
        (
            ESTADO_COMPLETO,
            "Sin cupos",
        ),
        (
            ESTADO_EN_CURSO,
            "En curso",
        ),
        (
            ESTADO_COMPLETADO,
            "Completado",
        ),
        (
            ESTADO_CANCELADO,
            "Cancelado",
        ),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    conductor = models.ForeignKey(
        Conductor,
        on_delete=models.PROTECT,
        related_name="viajes_programados",
    )

    vehiculo = models.ForeignKey(
        Vehiculo,
        on_delete=models.PROTECT,
        related_name="viajes_programados",
    )

    origen_direccion = models.CharField(
        max_length=255,
    )

    origen_latitud = models.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    origen_longitud = models.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    destino_direccion = models.CharField(
        max_length=255,
    )

    destino_latitud = models.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    destino_longitud = models.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    fecha_salida = models.DateTimeField(
        db_index=True,
    )

    asientos_totales = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
        ],
    )

    asientos_disponibles = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(0),
        ],
    )

    precio_por_asiento = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(0.01),
        ],
    )

    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default=ESTADO_PUBLICADO,
        db_index=True,
    )

    notas = models.TextField(
        blank=True,
        default="",
    )

    motivo_cancelacion = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    fecha_cancelacion = models.DateTimeField(
        blank=True,
        null=True,
    )

    fecha_inicio = models.DateTimeField(
        blank=True,
        null=True,
    )

    fecha_completado = models.DateTimeField(
        blank=True,
        null=True,
    )

    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
    )

    fecha_actualizacion = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = "Viaje programado"
        verbose_name_plural = (
            "Viajes programados"
        )

        ordering = [
            "fecha_salida",
            "-fecha_creacion",
        ]

        indexes = [
            models.Index(
                fields=[
                    "estado",
                    "fecha_salida",
                ],
            ),
            models.Index(
                fields=[
                    "conductor",
                    "estado",
                ],
            ),
        ]

    def __str__(self):
        return (
            f"{self.origen_direccion} → "
            f"{self.destino_direccion} "
            f"({self.fecha_salida})"
        )

    @property
    def asientos_reservados(self):
        return max(
            self.asientos_totales
            - self.asientos_disponibles,
            0,
        )


class ReservaViajeProgramado(models.Model):
    ESTADO_CONFIRMADA = "confirmada"
    ESTADO_CANCELADA = "cancelada"
    ESTADO_COMPLETADA = "completada"

    ESTADOS = [
        (
            ESTADO_CONFIRMADA,
            "Confirmada",
        ),
        (
            ESTADO_CANCELADA,
            "Cancelada",
        ),
        (
            ESTADO_COMPLETADA,
            "Completada",
        ),
    ]

    CANCELADO_POR_PASAJERO = "pasajero"
    CANCELADO_POR_CONDUCTOR = "conductor"
    CANCELADO_POR_SISTEMA = "sistema"

    CANCELADO_POR = [
        (
            CANCELADO_POR_PASAJERO,
            "Pasajero",
        ),
        (
            CANCELADO_POR_CONDUCTOR,
            "Conductor",
        ),
        (
            CANCELADO_POR_SISTEMA,
            "Sistema",
        ),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    viaje = models.ForeignKey(
        ViajeProgramado,
        on_delete=models.PROTECT,
        related_name="reservas",
    )

    pasajero = models.ForeignKey(
        Pasajero,
        on_delete=models.PROTECT,
        related_name="reservas_viajes_programados",
    )

    cantidad_asientos = (
        models.PositiveSmallIntegerField(
            validators=[
                MinValueValidator(1),
            ],
        )
    )

    precio_unitario = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    monto_total = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default=ESTADO_CONFIRMADA,
        db_index=True,
    )

    motivo_cancelacion = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    cancelado_por = models.CharField(
        max_length=20,
        choices=CANCELADO_POR,
        blank=True,
        default="",
    )

    fecha_reserva = models.DateTimeField(
        auto_now_add=True,
    )

    fecha_cancelacion = models.DateTimeField(
        blank=True,
        null=True,
    )

    fecha_completado = models.DateTimeField(
        blank=True,
        null=True,
    )

    fecha_actualizacion = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = (
            "Reserva de viaje programado"
        )

        verbose_name_plural = (
            "Reservas de viajes programados"
        )

        ordering = [
            "-fecha_reserva",
        ]

        indexes = [
            models.Index(
                fields=[
                    "pasajero",
                    "estado",
                ],
            ),
            models.Index(
                fields=[
                    "viaje",
                    "estado",
                ],
            ),
        ]

    def __str__(self):
        return (
            f"{self.pasajero} - "
            f"{self.viaje} - "
            f"{self.cantidad_asientos} asiento(s)"
        )