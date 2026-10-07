from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from App_taxi.models import (
    Conductor,
)

from apps.pasajeros.models import (
    Pasajero,
)


def obtener_conductor_autenticado(
    usuario,
):
    conductor = (
        Conductor.objects
        .select_related(
            "usuario",
        )
        .filter(
            usuario=usuario,
            activo=True,
            estado_verificacion="aprobado",
        )
        .first()
    )

    if not conductor:
        raise PermissionDenied(
            "Tu cuenta no tiene un conductor "
            "activo y aprobado."
        )

    return conductor


def obtener_pasajero_autenticado(
    usuario,
):
    pasajero = (
        Pasajero.objects
        .select_related(
            "usuario",
        )
        .filter(
            usuario=usuario,
        )
        .first()
    )

    if not pasajero:
        raise PermissionDenied(
            "Tu cuenta no tiene un perfil "
            "de pasajero."
        )

    return pasajero


def validar_propietario_viaje(
    viaje,
    conductor,
):
    if viaje.conductor_id != conductor.id:
        raise PermissionDenied(
            "Este viaje programado no "
            "pertenece a tu cuenta."
        )


def validar_propietario_reserva(
    reserva,
    pasajero,
):
    if reserva.pasajero_id != pasajero.id:
        raise PermissionDenied(
            "Esta reserva no pertenece "
            "a tu cuenta."
        )