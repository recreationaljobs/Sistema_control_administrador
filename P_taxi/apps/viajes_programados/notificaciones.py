"""Notificaciones de viajes programados."""

import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import (
    close_old_connections,
    transaction,
)

from App_taxi.models import (
    DispositivoNotificacion,
)

from App_taxi.notification_services import (
    enviar_notificacion_usuario,
)

from apps.pasajeros.models import (
    Pasajero,
)

from .models import (
    ViajeProgramado,
)
from apps.cuentas.permissions_modos import (
    filtro_modo_zenda,
    MODO_PASAJERO,
)

logger = logging.getLogger(__name__)


_notification_executor = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="notificaciones_viajes_programados",
)


def _enviar_notificacion_segura(
    *,
    usuario,
    titulo,
    mensaje,
    url,
    tag,
    datos,
):
    try:
        return enviar_notificacion_usuario(
            usuario=usuario,
            titulo=titulo,
            mensaje=mensaje,
            url=url,
            tag=tag,
            datos=datos,
            origen=DispositivoNotificacion.ORIGEN_ZENDA,
        )

    except Exception:
        logger.exception(
            "No se pudo enviar una notificación "
            "de viaje programado al usuario %s.",
            usuario.id,
        )

        return 0


def _construir_mensaje_viaje_programado(
    viaje,
):
    origen = str(
        viaje.origen_direccion or ""
    ).strip()

    destino = str(
        viaje.destino_direccion or ""
    ).strip()

    if not origen:
        origen = "Origen no especificado"

    if not destino:
        destino = "Destino no especificado"

    fecha = viaje.fecha_salida

    fecha_texto = fecha.strftime(
        "%d/%m/%Y %I:%M %p"
    )

    precio = viaje.precio_por_asiento

    asientos = viaje.asientos_disponibles

    texto_asientos = (
        "1 asiento disponible"
        if asientos == 1
        else f"{asientos} asientos disponibles"
    )

    return (
        f"{origen} → {destino}. "
        f"Salida: {fecha_texto}. "
        f"{texto_asientos}. "
        f"C$ {precio} por asiento."
    )


def _enviar_nuevo_viaje_programado_a_pasajeros(
    viaje_id,
):
    close_old_connections()

    try:
        viaje = (
            ViajeProgramado.objects
            .select_related(
                "conductor",
                "conductor__usuario",
                "vehiculo",
            )
            .filter(
                pk=viaje_id,
                estado="publicado",
            )
            .first()
        )

        if not viaje:
            return 0

        pasajeros = (
            Pasajero.objects
            .select_related("usuario")
            .filter(
                filtro_modo_zenda(
                    MODO_PASAJERO,
                    prefijo="usuario__",
                ),

                estado=Pasajero.ESTADO_ACTIVO,

                usuario__isnull=False,

                usuario__is_active=True,

                usuario__dispositivos_notificacion__activo=True,

                usuario__dispositivos_notificacion__origen=(
                    DispositivoNotificacion.ORIGEN_ZENDA
                ),
            )
            .exclude(
                usuario_id=viaje.conductor.usuario_id,
            )
            .distinct()
        )

        titulo = "Nuevo viaje programado disponible"

        mensaje = (
            _construir_mensaje_viaje_programado(
                viaje
            )
        )

        enviados = 0

        for pasajero in pasajeros.iterator():
            if not pasajero.usuario_id:
                continue

            pasajero.usuario.refresh_from_db()

            if (
                not pasajero.usuario.is_active
                or pasajero.usuario.modo_zenda_actual
                != MODO_PASAJERO
            ):
                continue

            enviados += _enviar_notificacion_segura(
                usuario=pasajero.usuario,
                titulo=titulo,
                mensaje=mensaje,
                url=(
                    "/passenger/"
                    "scheduled-trips"
                ),
                tag=(
                    "viaje_programado_"
                    f"{viaje.id}"
                ),
                datos={
                    "tipo": (
                        "nuevo_viaje_programado"
                    ),
                    "viaje_programado_id": (
                        viaje.id
                    ),
                    "origen": (
                        viaje.origen_direccion
                    ),
                    "destino": (
                        viaje.destino_direccion
                    ),
                    "fecha_salida": (
                        viaje.fecha_salida.isoformat()
                    ),
                    "precio_por_asiento": (
                        viaje.precio_por_asiento
                    ),
                    "asientos_disponibles": (
                        viaje.asientos_disponibles
                    ),
                },
            )

        logger.info(
            "Viaje programado %s notificado "
            "a %s dispositivo(s) de pasajeros.",
            viaje.id,
            enviados,
        )

        return enviados

    except Exception:
        logger.exception(
            "No fue posible notificar "
            "el viaje programado %s.",
            viaje_id,
        )

        return 0

    finally:
        close_old_connections()


def programar_notificacion_nuevo_viaje_programado(
    *,
    viaje_id,
):
    """
    Envía las notificaciones solamente después
    de confirmar la transacción.
    """

    def iniciar_envio():
        _notification_executor.submit(
            _enviar_nuevo_viaje_programado_a_pasajeros,
            viaje_id,
        )

    transaction.on_commit(
        iniciar_envio
    )