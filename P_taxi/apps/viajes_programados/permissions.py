from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from apps.cuentas.permissions_modos import (
    obtener_conductor_zenda,
    obtener_pasajero_zenda,
)


# ==============================================
# CONDUCTOR AUTENTICADO
# ==============================================

def obtener_conductor_autenticado(
    usuario,
):
    return obtener_conductor_zenda(
        usuario
    )


# ==============================================
# PASAJERO AUTENTICADO
# ==============================================

def obtener_pasajero_autenticado(
    usuario,
):
    return obtener_pasajero_zenda(
        usuario
    )


# ==============================================
# PROPIETARIO DEL VIAJE
# ==============================================

def validar_propietario_viaje(
    viaje,
    conductor,
):
    if viaje.conductor_id != conductor.id:
        raise PermissionDenied(
            "Este viaje programado no "
            "pertenece a tu cuenta."
        )


# ==============================================
# PROPIETARIO DE LA RESERVA
# ==============================================

def validar_propietario_reserva(
    reserva,
    pasajero,
):
    if reserva.pasajero_id != pasajero.id:
        raise PermissionDenied(
            "Esta reserva no pertenece "
            "a tu cuenta."
        )


# ==============================================
# IMPEDIR RESERVAR UN VIAJE PROPIO
# ==============================================

def validar_reserva_viaje_propio(
    viaje,
    pasajero,
):
    if (
        viaje.conductor.usuario_id
        == pasajero.usuario_id
    ):
        raise ValidationError(
            "No puedes reservar asientos "
            "en tu propio viaje programado."
        )