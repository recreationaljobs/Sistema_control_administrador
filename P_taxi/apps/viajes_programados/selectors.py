from django.db.models import (
    Prefetch,
)

from django.utils import timezone

from .models import (
    ReservaViajeProgramado,
    ViajeProgramado,
)


def viaje_programado_queryset():
    return (
        ViajeProgramado.objects
        .select_related(
            "conductor",
            "conductor__usuario",
            "vehiculo",
            "vehiculo__tipo_vehiculo",
        )
        .prefetch_related(
            Prefetch(
                "reservas",
                queryset=(
                    ReservaViajeProgramado.objects
                    .select_related(
                        "pasajero",
                        "pasajero__usuario",
                    )
                    .order_by(
                        "-fecha_reserva",
                    )
                ),
            )
        )
    )


def obtener_viaje_programado(
    viaje_id,
):
    return (
        viaje_programado_queryset()
        .get(
            pk=viaje_id,
        )
    )


def viajes_programados_conductor(
    conductor,
):
    return (
        viaje_programado_queryset()
        .filter(
            conductor=conductor,
        )
        .order_by(
            "-fecha_salida",
        )
    )


def buscar_viajes_programados(
    *,
    origen=None,
    destino=None,
    fecha=None,
):
    queryset = (
        viaje_programado_queryset()
        .filter(
            estado__in=[
                ViajeProgramado
                .ESTADO_PUBLICADO,

                ViajeProgramado
                .ESTADO_COMPLETO,
            ],
            fecha_salida__gte=(
                timezone.now()
            ),
        )
    )

    if origen:
        queryset = queryset.filter(
            origen_direccion__icontains=(
                origen.strip()
            )
        )

    if destino:
        queryset = queryset.filter(
            destino_direccion__icontains=(
                destino.strip()
            )
        )

    if fecha:
        queryset = queryset.filter(
            fecha_salida__date=fecha,
        )

    return queryset.order_by(
        "fecha_salida",
    )


def reservas_pasajero(
    pasajero,
):
    return (
        ReservaViajeProgramado.objects
        .select_related(
            "viaje",
            "viaje__conductor",
            "viaje__conductor__usuario",
            "viaje__vehiculo",
            "viaje__vehiculo__tipo_vehiculo",
        )
        .filter(
            pasajero=pasajero,
        )
        .order_by(
            "-fecha_reserva",
        )
    )


def reservas_viaje(
    viaje,
):
    return (
        ReservaViajeProgramado.objects
        .select_related(
            "pasajero",
            "pasajero__usuario",
        )
        .filter(
            viaje=viaje,
        )
        .order_by(
            "-fecha_reserva",
        )
    )