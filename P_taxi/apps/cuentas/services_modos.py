"""Servicios para gestionar los modos de usuario Zenda."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from App_taxi.models import (
    Usuario,
    Conductor,
    AsignacionVehiculo,
)

from apps.pasajeros.models import Pasajero

from apps.viajes.models import (
    Viaje,
    PagoViaje,
    OfertaViaje,
)

from apps.viajes.notificaciones import (
    programar_notificacion_viaje,
)

from apps.viajes_programados.models import (
    ViajeProgramado,
    ReservaViajeProgramado,
)

from apps.seguimiento.services import (
    desconectar_conductor,
)


# ==========================================
# CONSTANTES
# ==========================================

MODO_PASAJERO = "pasajero"
MODO_CONDUCTOR = "taxista"

MODOS_ZENDA = (
    MODO_PASAJERO,
    MODO_CONDUCTOR,
)

ESTADOS_VIAJES_ACTIVOS = (
    "buscando_conductor",
    "aceptado",
    "conductor_en_camino",
    "conductor_llego",
    "en_curso",
)


# ==========================================
# VALIDAR CUENTA ZENDA
# ==========================================

def es_cuenta_zenda(usuario):
    return bool(
        usuario
        and usuario.is_authenticated
        and usuario.is_active
        and usuario.rol_id
        and usuario.rol.activo
        and usuario.rol.codigo in MODOS_ZENDA
    )


# ==========================================
# OBTENER PERFIL PASAJERO
# ==========================================

def obtener_perfil_pasajero(usuario):
    return (
        Pasajero.objects
        .filter(
            usuario_id=usuario.pk
        )
        .first()
    )


# ==========================================
# OBTENER PERFIL CONDUCTOR
# ==========================================

def obtener_perfil_conductor(usuario):
    return (
        Conductor.objects
        .filter(
            usuario_id=usuario.pk
        )
        .first()
    )


# ==========================================
# VALIDAR PERFIL CONDUCTOR
# ==========================================

def obtener_motivo_bloqueo_conductor(
    conductor,
):
    if conductor is None:
        return (
            "Debes completar el registro "
            "como conductor."
        )

    if not conductor.habilitado_zenda:
        return (
            "Tu perfil no está habilitado "
            "para utilizar Zenda."
        )

    if not conductor.activo:
        return (
            "Tu perfil de conductor "
            "no está activo."
        )

    if conductor.estado_verificacion != "aprobado":
        return (
            "Tu perfil de conductor "
            "no está aprobado."
        )

    asignaciones = list(
        AsignacionVehiculo.objects
        .select_related(
            "vehiculo",
            "vehiculo__tipo_vehiculo",
        )
        .filter(
            conductor=conductor,
            activa=True,
        )[:2]
    )

    if len(asignaciones) != 1:
        return (
            "Debes tener un vehículo "
            "asignado correctamente."
        )

    vehiculo = asignaciones[0].vehiculo

    if vehiculo.estado_verificacion != "aprobado":
        return (
            "Tu vehículo no está aprobado."
        )

    if (
        not vehiculo.tipo_vehiculo_id
        or not vehiculo.tipo_vehiculo.activo
    ):
        return (
            "El tipo de vehículo "
            "no está habilitado."
        )

    return None


# ==========================================
# VALIDAR VIAJES NORMALES ACTIVOS
# ==========================================

def usuario_tiene_viaje_activo(usuario):
    pasajero = obtener_perfil_pasajero(
        usuario
    )

    conductor = obtener_perfil_conductor(
        usuario
    )

    if pasajero is None and conductor is None:
        return False

    filtro = Q()

    if pasajero is not None:
        filtro |= Q(
            pasajero_id=pasajero.pk
        )

    if conductor is not None:
        filtro |= Q(
            conductor_id=conductor.pk
        )

    return (
        Viaje.objects
        .filter(
            filtro,
            estado__in=ESTADOS_VIAJES_ACTIVOS,
        )
        .exists()
    )


# ==========================================
# VALIDAR VIAJES PROGRAMADOS ACTIVOS
# ==========================================

def usuario_tiene_viaje_programado_activo(
    usuario,
):
    conductor = obtener_perfil_conductor(
        usuario
    )

    pasajero = obtener_perfil_pasajero(
        usuario
    )

    if conductor is not None:

        tiene_viaje = (
            ViajeProgramado.objects
            .filter(
                conductor=conductor,
                estado=(
                    ViajeProgramado.ESTADO_EN_CURSO
                ),
            )
            .exists()
        )

        if tiene_viaje:
            return True

    if pasajero is not None:

        tiene_reserva = (
            ReservaViajeProgramado.objects
            .filter(
                pasajero=pasajero,
                estado=(
                    ReservaViajeProgramado
                    .ESTADO_CONFIRMADA
                ),
                viaje__estado=(
                    ViajeProgramado
                    .ESTADO_EN_CURSO
                ),
            )
            .exists()
        )

        if tiene_reserva:
            return True

    return False


# ==========================================
# VALIDAR PAGOS PENDIENTES
# ==========================================

def usuario_tiene_pago_pendiente(usuario):
    pasajero = obtener_perfil_pasajero(
        usuario
    )

    conductor = obtener_perfil_conductor(
        usuario
    )

    if pasajero is None and conductor is None:
        return False

    filtro = Q()

    if pasajero is not None:
        filtro |= Q(
            pasajero_id=pasajero.pk
        )

    if conductor is not None:
        filtro |= Q(
            conductor_id=conductor.pk
        )

    return (
        Viaje.objects
        .filter(
            filtro,
            estado="completado",
            pago__estado=(
                PagoViaje.ESTADO_PENDIENTE
            ),
        )
        .exists()
    )


# ==========================================
# MOTIVO DE BLOQUEO DEL CAMBIO
# ==========================================

def obtener_motivo_bloqueo_cambio_modo(
    usuario,
):
    if usuario_tiene_viaje_activo(usuario):
        return (
            "No puedes cambiar de modo mientras "
            "tienes un viaje activo."
        )

    if usuario_tiene_viaje_programado_activo(
        usuario
    ):
        return (
            "Debes finalizar tu viaje programado "
            "antes de cambiar de modo."
        )

    if usuario_tiene_pago_pendiente(usuario):
        return (
            "Tienes un pago pendiente de confirmar. "
            "Completa el cierre del viaje."
        )

    return None


# ==========================================
# CONSULTAR MODOS DISPONIBLES
# ==========================================

def obtener_modos_zenda(usuario):
    pasajero = obtener_perfil_pasajero(
        usuario
    )

    conductor = obtener_perfil_conductor(
        usuario
    )

    motivo_conductor = (
        obtener_motivo_bloqueo_conductor(
            conductor
        )
    )

    pasajero_habilitado = (
        pasajero is None
        or pasajero.estado == Pasajero.ESTADO_ACTIVO
    )

    viaje_activo = (
        usuario_tiene_viaje_activo(
            usuario
        )
    )

    viaje_programado_activo = (
        usuario_tiene_viaje_programado_activo(
            usuario
        )
    )

    pago_pendiente = (
        usuario_tiene_pago_pendiente(
            usuario
        )
    )

    motivo_bloqueo = None

    if viaje_activo:
        motivo_bloqueo = (
            "No puedes cambiar de modo mientras "
            "tienes un viaje activo."
        )

    elif viaje_programado_activo:
        motivo_bloqueo = (
            "Debes finalizar tu viaje programado "
            "antes de cambiar de modo."
        )

    elif pago_pendiente:
        motivo_bloqueo = (
            "Tienes un pago pendiente de confirmar. "
            "Completa el cierre del viaje."
        )

    return {
        "modo_actual": (
            usuario.modo_zenda_actual
        ),

        "rol_original": (
            usuario.rol.codigo
            if usuario.rol_id
            else None
        ),

        "tiene_viaje_activo": (
            viaje_activo
        ),

        "tiene_viaje_programado_activo": (
            viaje_programado_activo
        ),

        "tiene_pago_pendiente": (
            pago_pendiente
        ),

        "puede_cambiar_modo": (
            motivo_bloqueo is None
        ),

        "motivo_bloqueo_cambio": (
            motivo_bloqueo
        ),

        "modos_disponibles": {

            "pasajero": {
                "perfil_creado": (
                    pasajero is not None
                ),

                "habilitado": (
                    pasajero_habilitado
                ),

                "requiere_registro": False,

                "estado": (
                    pasajero.estado
                    if pasajero
                    else None
                ),

                "motivo_bloqueo": (
                    None
                    if pasajero_habilitado
                    else (
                        "Tu perfil de pasajero "
                        "está suspendido o bloqueado."
                    )
                ),
            },

            "taxista": {
                "perfil_creado": (
                    conductor is not None
                ),

                "habilitado": (
                    motivo_conductor is None
                ),

                "requiere_registro": (
                    conductor is None
                ),

                "estado_verificacion": (
                    conductor.estado_verificacion
                    if conductor
                    else None
                ),

                "motivo_bloqueo": (
                    motivo_conductor
                ),
            },
        },
    }


# ==========================================
# CREAR PERFIL PASAJERO AUTOMATICAMENTE
# ==========================================

def obtener_o_crear_pasajero(usuario):
    pasajero, creado = (
        Pasajero.objects.get_or_create(
            usuario=usuario,
            defaults={
                "estado": Pasajero.ESTADO_ACTIVO,
            },
        )
    )

    if pasajero.estado != Pasajero.ESTADO_ACTIVO:
        raise PermissionDenied(
            "Tu perfil de pasajero está "
            "suspendido o bloqueado."
        )

    return pasajero, creado


# ==========================================
# CANCELAR CONTRAOFERTAS POR CAMBIO DE MODO
# ==========================================

@transaction.atomic
def cancelar_ofertas_por_cambio_modo(
    conductor,
):
    ahora = timezone.now()

    # Las ofertas que ya expiraron se marcan
    # como vencidas.

    OfertaViaje.objects.filter(
        conductor=conductor,
        estado="pendiente",
        fecha_vencimiento__lte=ahora,
    ).update(
        estado="vencida",
        fecha_respuesta=ahora,
        fecha_actualizacion=ahora,
    )

    # Retirar las ofertas que siguen vigentes.

    ofertas = list(
        OfertaViaje.objects
        .select_for_update()
        .filter(
            conductor=conductor,
            estado="pendiente",
        )
    )

    if not ofertas:
        return 0

    ofertas_ids = [
        oferta.pk
        for oferta in ofertas
    ]

    OfertaViaje.objects.filter(
        pk__in=ofertas_ids,
        estado="pendiente",
    ).update(
        estado="cancelada",
        fecha_respuesta=ahora,
        fecha_actualizacion=ahora,
    )

    for oferta in ofertas:

        programar_notificacion_viaje(
            usuario=oferta.viaje.pasajero.usuario,
            titulo="Contraoferta retirada",
            mensaje=(
                "El conductor ya no se encuentra "
                "disponible para esta propuesta."
            ),
            tipo="contraoferta_cancelada",
            viaje_id=oferta.viaje_id,
            oferta_id=oferta.pk,
        )

    return len(ofertas)


# ==========================================
# CAMBIAR MODO ZENDA
# ==========================================

@transaction.atomic
def cambiar_modo_zenda(
    *,
    usuario,
    modo,
):
    # ======================================
    # BLOQUEAR CUENTA
    # ======================================

    usuario = (
        Usuario.objects
        .select_for_update()
        .get(pk=usuario.pk)
    )

    if not es_cuenta_zenda(usuario):
        raise PermissionDenied(
            "Esta cuenta no está habilitada "
            "para utilizar Zenda."
        )

    if modo not in MODOS_ZENDA:
        raise ValidationError({
            "modo": (
                "El modo seleccionado "
                "no es válido."
            ),
        })

    modo_anterior = (
        usuario.modo_zenda_actual
    )

    # ======================================
    # BLOQUEAR PERFILES
    # ======================================

    conductor = (
        Conductor.objects
        .select_for_update()
        .filter(
            usuario=usuario
        )
        .first()
    )

    pasajero = (
        Pasajero.objects
        .select_for_update()
        .filter(
            usuario=usuario
        )
        .first()
    )

    # ======================================
    # VALIDAR VIAJES Y PAGOS
    # ======================================

    if modo_anterior != modo:

        motivo = (
            obtener_motivo_bloqueo_cambio_modo(
                usuario
            )
        )

        if motivo:
            raise ValidationError({
                "detail": motivo,
                "codigo": (
                    "cambio_modo_bloqueado"
                ),
            })

    # ======================================
    # CAMBIAR A PASAJERO
    # ======================================

    if modo == MODO_PASAJERO:

        pasajero, creado = (
            obtener_o_crear_pasajero(
                usuario
            )
        )

        if (
            conductor is not None
            and modo_anterior != MODO_PASAJERO
        ):

            # Desconectar del mapa.

            desconectar_conductor(
                usuario
            )

            # Retirar las contraofertas.

            cancelar_ofertas_por_cambio_modo(
                conductor
            )

    # ======================================
    # CAMBIAR A CONDUCTOR
    # ======================================

    elif modo == MODO_CONDUCTOR:

        if conductor is None:
            raise ValidationError({
                "detail": (
                    "Debes completar tu registro "
                    "como conductor."
                ),
                "codigo": (
                    "registro_conductor_requerido"
                ),
                "requiere_registro": True,
            })

        motivo = (
            obtener_motivo_bloqueo_conductor(
                conductor
            )
        )

        if motivo:
            raise PermissionDenied(
                motivo
            )

    # ======================================
    # GUARDAR MODO ACTIVO
    # ======================================

    if usuario.modo_zenda != modo:

        usuario.modo_zenda = modo

        usuario.save(
            update_fields=[
                "modo_zenda",
            ]
        )

    # Se conserva el rol administrativo.
    # Se conserva el token.
    # Se conservan ambos perfiles.
    # Se conserva el vehículo y su asignación.

    return usuario