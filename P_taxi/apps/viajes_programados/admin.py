from django.contrib import admin

from .models import (
    ReservaViajeProgramado,
    ViajeProgramado,
)


@admin.register(ViajeProgramado)
class ViajeProgramadoAdmin(
    admin.ModelAdmin
):
    list_display = [
        "id",
        "conductor",
        "origen_direccion",
        "destino_direccion",
        "fecha_salida",
        "asientos_disponibles",
        "precio_por_asiento",
        "estado",
    ]

    list_filter = [
        "estado",
        "fecha_salida",
    ]

    search_fields = [
        "origen_direccion",
        "destino_direccion",
        "conductor__nombre",
        "conductor__apellido",
        "vehiculo__placa",
    ]


@admin.register(ReservaViajeProgramado)
class ReservaViajeProgramadoAdmin(
    admin.ModelAdmin
):
    list_display = [
        "id",
        "viaje",
        "pasajero",
        "cantidad_asientos",
        "monto_total",
        "estado",
        "fecha_reserva",
    ]

    list_filter = [
        "estado",
        "fecha_reserva",
    ]