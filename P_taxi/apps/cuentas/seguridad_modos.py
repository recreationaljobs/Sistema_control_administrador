from django.core.exceptions import ValidationError
from django.db import transaction

from App_taxi.models import Usuario

from apps.pasajeros.models import Pasajero

from .permissions_modos import (
    validar_modo_zenda,
    obtener_conductor_zenda,
    obtener_pasajero_zenda,
)

from rest_framework.exceptions import PermissionDenied


# ==============================================
# BLOQUEAR CUENTA Y VALIDAR MODO ACTIVO
# ==============================================

def bloquear_cuenta_modo(usuario_id, modo):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError(
            "La validación debe ejecutarse "
            "dentro de una transacción."
        )

    if not usuario_id:
        raise ValidationError(
            "El perfil no tiene una cuenta vinculada."
        )

    try:
        usuario = (
            Usuario.objects
            .select_for_update()
            .get(pk=usuario_id)
        )

    except Usuario.DoesNotExist:
        raise ValidationError(
            "La cuenta no existe."
        )

    try:
        validar_modo_zenda(
            usuario,
            modo,
        )

    except PermissionDenied as error:
        raise ValidationError(
            str(error.detail)
        )

    return usuario


# ==============================================
# VALIDAR CONDUCTOR
# ==============================================

def bloquear_cuenta_conductor(conductor):
    usuario = bloquear_cuenta_modo(
        conductor.usuario_id,
        "taxista",
    )

    try:
        perfil = obtener_conductor_zenda(
            usuario
        )

    except PermissionDenied as error:
        raise ValidationError(
            str(error.detail)
        )

    if perfil.pk != conductor.pk:
        raise ValidationError(
            "El perfil de conductor no corresponde "
            "a la cuenta autenticada."
        )

    return usuario


# ==============================================
# VALIDAR PASAJERO
# ==============================================

def bloquear_cuenta_pasajero(pasajero):
    usuario = bloquear_cuenta_modo(
        pasajero.usuario_id,
        "pasajero",
    )

    try:
        perfil = obtener_pasajero_zenda(
            usuario
        )

    except PermissionDenied as error:
        raise ValidationError(
            str(error.detail)
        )

    if perfil.pk != pasajero.pk:
        raise ValidationError(
            "El perfil de pasajero no corresponde "
            "a la cuenta autenticada."
        )

    return usuario


# ==============================================
# IMPEDIR VIAJES CON LA MISMA CUENTA
# ==============================================

def validar_viaje_no_propio(
    pasajero,
    conductor,
):
    if (
        conductor.usuario_id
        and pasajero.usuario_id
        == conductor.usuario_id
    ):
        raise ValidationError(
            "No puedes realizar un viaje "
            "con tu propia cuenta."
        )