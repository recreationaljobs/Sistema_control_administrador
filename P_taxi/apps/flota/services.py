"""Casos de uso de flota y vinculación."""
# ==========================================
# VALIDAR EDICION DE VEHICULO
# ==========================================

ESTADOS_VIAJE_ACTIVO = (
    "buscando_conductor",
    "aceptado",
    "conductor_en_camino",
    "conductor_llego",
    "en_curso",
)


def tiene_viaje_activo_vehiculo(
    *,
    conductor,
    vehiculo,
):
    from django.db.models import Q
    from apps.viajes.models import Viaje

    return (
        Viaje.objects
        .filter(
            Q(conductor_id=conductor.pk)
            | Q(vehiculo_id=vehiculo.pk),
            estado__in=ESTADOS_VIAJE_ACTIVO,
        )
        .exists()
    )


def obtener_motivo_bloqueo_edicion_vehiculo(
    *,
    conductor,
    vehiculo,
):
    # VALIDAR CONDUCTOR

    if not conductor:
        return (
            "La cuenta no tiene un perfil "
            "de conductor."
        )

    if not conductor.activo:
        return (
            "Tu perfil de conductor "
            "no está activo."
        )

    if conductor.estado_verificacion != "aprobado":
        return (
            "Tu perfil de conductor "
            "debe estar aprobado."
        )

    # VALIDAR PROPIEDAD

    if (
        vehiculo.tipo_propiedad != "conductor"
        or vehiculo.propietario_conductor_id
        != conductor.pk
    ):
        return (
            "Solo puedes modificar vehículos "
            "de tu propiedad."
        )

    # VALIDAR ESTADO DEL VEHICULO

    if vehiculo.estado_verificacion == "suspendido":
        return (
            "El vehículo está suspendido. "
            "Contacta con administración."
        )

    # VALIDAR ASIGNACION A OTRO CONDUCTOR

    from App_taxi.models import AsignacionVehiculo

    asignado_a_otro = (
        AsignacionVehiculo.objects
        .filter(
            vehiculo=vehiculo,
            activa=True,
        )
        .exclude(
            conductor=conductor,
        )
        .exists()
    )

    if asignado_a_otro:
        return (
            "El vehículo está asignado "
            "a otro conductor."
        )

    # VALIDAR VIAJES ACTIVOS

    if tiene_viaje_activo_vehiculo(
        conductor=conductor,
        vehiculo=vehiculo,
    ):
        return (
            "No puedes modificar el vehículo "
            "mientras tienes un viaje activo. "
            "Finaliza el viaje e inténtalo nuevamente."
        )

    return None


def puede_editar_vehiculo(
    *,
    conductor,
    vehiculo,
):
    return (
        obtener_motivo_bloqueo_edicion_vehiculo(
            conductor=conductor,
            vehiculo=vehiculo,
        )
        is None
    )