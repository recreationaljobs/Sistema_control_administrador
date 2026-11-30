from django.db.models import Q

from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from App_taxi.models import Conductor

from apps.pasajeros.models import Pasajero


MODO_PASAJERO = "pasajero"
MODO_CONDUCTOR = "taxista"

MODOS_ZENDA = (
    MODO_PASAJERO,
    MODO_CONDUCTOR,
)


# ==============================================
# VALIDAR CUENTA ZENDA
# ==============================================

def validar_cuenta_zenda(usuario):
    if (
        not usuario
        or not usuario.is_authenticated
        or not usuario.is_active
    ):
        raise PermissionDenied(
            "Tu cuenta no está habilitada."
        )

    if (
        not usuario.rol_id
        or not usuario.rol.activo
        or usuario.rol.codigo not in MODOS_ZENDA
    ):
        raise PermissionDenied(
            "Esta cuenta no puede utilizar Zenda."
        )

    return usuario


# ==============================================
# VALIDAR MODO ACTIVO
# ==============================================

def validar_modo_zenda(usuario, modo):
    validar_cuenta_zenda(usuario)

    if usuario.modo_zenda_actual != modo:
        nombre_modo = (
            "conductor"
            if modo == MODO_CONDUCTOR
            else "pasajero"
        )

        raise PermissionDenied(
            f"Debes cambiar al modo {nombre_modo} "
            "para realizar esta operación."
        )

    return usuario


# ==============================================
# OBTENER PASAJERO ACTIVO
# ==============================================

def obtener_pasajero_zenda(usuario):
    validar_modo_zenda(
        usuario,
        MODO_PASAJERO,
    )

    pasajero = (
        Pasajero.objects
        .select_related("usuario")
        .filter(
            usuario=usuario,
            estado=Pasajero.ESTADO_ACTIVO,
        )
        .first()
    )

    if pasajero is None:
        raise PermissionDenied(
            "Tu cuenta no tiene un perfil "
            "de pasajero activo."
        )

    return pasajero


# ==============================================
# OBTENER CONDUCTOR ACTIVO
# ==============================================

def obtener_conductor_zenda(usuario):
    validar_modo_zenda(
        usuario,
        MODO_CONDUCTOR,
    )

    conductor = (
        Conductor.objects
        .select_related("usuario")
        .filter(
            usuario=usuario,
            activo=True,
            habilitado_zenda=True,
            estado_verificacion="aprobado",
        )
        .first()
    )

    if conductor is None:
        raise PermissionDenied(
            "Tu cuenta no tiene un perfil "
            "de conductor habilitado."
        )

    return conductor


# ==============================================
# FILTRAR USUARIOS POR MODO
# ==============================================

def filtro_modo_zenda(
    modo,
    prefijo="",
):
    if modo not in MODOS_ZENDA:
        raise ValueError(
            "Modo Zenda no válido."
        )

    filtro_explicito = Q(
        **{
            f"{prefijo}modo_zenda": modo,
        }
    )

    filtro_heredado = (
        Q(
            **{
                f"{prefijo}modo_zenda__isnull": True,
            }
        )
        | Q(
            **{
                f"{prefijo}modo_zenda": "",
            }
        )
    ) & Q(
        **{
            f"{prefijo}rol__codigo": modo,
        }
    )

    filtro_cuenta = Q(
        **{
            f"{prefijo}is_active": True,
            f"{prefijo}rol__activo": True,
            f"{prefijo}rol__codigo__in": MODOS_ZENDA,
        }
    )

    return (
        filtro_cuenta
        & (
            filtro_explicito
            | filtro_heredado
        )
    )


# ==============================================
# PERMISOS DRF
# ==============================================

class EsModoPasajero(BasePermission):
    message = (
        "Debes estar en modo pasajero "
        "para realizar esta operación."
    )

    def has_permission(self, request, view):
        obtener_pasajero_zenda(request.user)

        return True


class EsModoConductor(BasePermission):
    message = (
        "Debes estar en modo conductor "
        "para realizar esta operación."
    )

    def has_permission(self, request, view):
        obtener_conductor_zenda(request.user)

        return True