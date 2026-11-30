"""Servicios de viajes programados."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from App_taxi.models import (
    AsignacionVehiculo,
)

from apps.cuentas.seguridad_modos import (
    bloquear_cuenta_conductor,
    bloquear_cuenta_pasajero,
    validar_viaje_no_propio,
)

from .models import (
    ReservaViajeProgramado,
    ViajeProgramado,
)

from .notificaciones import (
    programar_notificacion_nuevo_viaje_programado,
)


# ==========================================
# OBTENER VEHICULO ACTIVO
# ==========================================

def obtener_vehiculo_activo_conductor(
    conductor,
):
    asignacion = (
        AsignacionVehiculo.objects
        .select_related(
            "vehiculo",
            "vehiculo__tipo_vehiculo",
        )
        .filter(
            conductor=conductor,
            activa=True,
            vehiculo__estado_verificacion="aprobado",
        )
        .first()
    )

    if not asignacion:
        raise ValidationError(
            "No tienes un vehículo activo "
            "y aprobado asignado."
        )

    return asignacion.vehiculo


# ==========================================
# PUBLICAR VIAJE PROGRAMADO
# ==========================================

@transaction.atomic
def publicar_viaje_programado(
    *,
    conductor,
    origen_direccion,
    origen_latitud,
    origen_longitud,
    destino_direccion,
    destino_latitud,
    destino_longitud,
    fecha_salida,
    asientos_totales,
    precio_por_asiento,
    notas="",
):
    bloquear_cuenta_conductor(
        conductor
    )

    if fecha_salida <= timezone.now():
        raise ValidationError(
            "La fecha de salida debe ser futura."
        )

    try:
        asientos_totales = int(
            asientos_totales
        )

    except (
        TypeError,
        ValueError,
    ):
        raise ValidationError(
            "La cantidad de asientos "
            "no es válida."
        )

    if asientos_totales < 1:
        raise ValidationError(
            "Debes publicar al menos "
            "un asiento."
        )

    precio_por_asiento = Decimal(
        str(precio_por_asiento)
    ).quantize(
        Decimal("0.01")
    )

    if precio_por_asiento <= 0:
        raise ValidationError(
            "El precio por asiento debe "
            "ser mayor que cero."
        )

    vehiculo = (
        obtener_vehiculo_activo_conductor(
            conductor
        )
    )

    tipo_vehiculo = getattr(
        vehiculo,
        "tipo_vehiculo",
        None,
    )

    capacidad = getattr(
        tipo_vehiculo,
        "capacidad_pasajeros",
        None,
    )

    if (
        capacidad
        and asientos_totales > capacidad
    ):
        raise ValidationError(
            f"El vehículo admite un máximo "
            f"de {capacidad} pasajero(s)."
        )

    viaje = ViajeProgramado.objects.create(
        conductor=conductor,

        vehiculo=vehiculo,

        origen_direccion=(
            origen_direccion.strip()
        ),

        origen_latitud=origen_latitud,

        origen_longitud=origen_longitud,

        destino_direccion=(
            destino_direccion.strip()
        ),

        destino_latitud=destino_latitud,

        destino_longitud=destino_longitud,

        fecha_salida=fecha_salida,

        asientos_totales=asientos_totales,

        asientos_disponibles=asientos_totales,

        precio_por_asiento=precio_por_asiento,

        estado=(
            ViajeProgramado.ESTADO_PUBLICADO
        ),

        notas=(notas or "").strip(),
    )

    programar_notificacion_nuevo_viaje_programado(
        viaje_id=viaje.id,
    )

    return viaje


# ==========================================
# RESERVAR VIAJE PROGRAMADO
# ==========================================

@transaction.atomic
def reservar_viaje_programado(
    *,
    viaje_id,
    pasajero,
    cantidad_asientos,
):
    bloquear_cuenta_pasajero(
        pasajero
    )

    try:
        cantidad_asientos = int(
            cantidad_asientos
        )

    except (
        TypeError,
        ValueError,
    ):
        raise ValidationError(
            "La cantidad de asientos "
            "no es válida."
        )

    if cantidad_asientos < 1:
        raise ValidationError(
            "Debes reservar al menos "
            "un asiento."
        )

    try:
        viaje = (
            ViajeProgramado.objects
            .select_for_update()
            .select_related(
                "conductor",
                "vehiculo",
            )
            .get(
                pk=viaje_id,
            )
        )

    except ViajeProgramado.DoesNotExist:
        raise ValidationError(
            "El viaje programado no existe."
        )

    # Impedir reservar un viaje propio.

    validar_viaje_no_propio(
        pasajero=pasajero,
        conductor=viaje.conductor,
    )

    if viaje.estado not in [
        ViajeProgramado.ESTADO_PUBLICADO,
        ViajeProgramado.ESTADO_COMPLETO,
    ]:
        raise ValidationError(
            "Este viaje ya no permite reservas."
        )

    if viaje.fecha_salida <= timezone.now():
        raise ValidationError(
            "Este viaje ya alcanzó su "
            "fecha de salida."
        )

    reserva_activa = (
        ReservaViajeProgramado.objects
        .filter(
            viaje=viaje,
            pasajero=pasajero,
            estado=(
                ReservaViajeProgramado
                .ESTADO_CONFIRMADA
            ),
        )
        .exists()
    )

    if reserva_activa:
        raise ValidationError(
            "Ya tienes una reserva activa "
            "para este viaje."
        )

    if (
        viaje.asientos_disponibles
        < cantidad_asientos
    ):
        raise ValidationError(
            "No hay suficientes asientos "
            "disponibles."
        )

    precio_unitario = (
        viaje.precio_por_asiento
    )

    monto_total = (
        precio_unitario
        * cantidad_asientos
    )

    reserva = (
        ReservaViajeProgramado.objects.create(
            viaje=viaje,

            pasajero=pasajero,

            cantidad_asientos=(
                cantidad_asientos
            ),

            precio_unitario=(
                precio_unitario
            ),

            monto_total=monto_total,

            estado=(
                ReservaViajeProgramado
                .ESTADO_CONFIRMADA
            ),
        )
    )

    viaje.asientos_disponibles -= (
        cantidad_asientos
    )

    if viaje.asientos_disponibles == 0:

        viaje.estado = (
            ViajeProgramado.ESTADO_COMPLETO
        )

    else:

        viaje.estado = (
            ViajeProgramado.ESTADO_PUBLICADO
        )

    viaje.save(
        update_fields=[
            "asientos_disponibles",
            "estado",
            "fecha_actualizacion",
        ]
    )

    return reserva


# ==========================================
# CANCELAR RESERVA PROGRAMADA
# ==========================================

@transaction.atomic
def cancelar_reserva_programada(
    *,
    reserva_id,
    pasajero,
    motivo,
):
    bloquear_cuenta_pasajero(
        pasajero
    )

    # Consultar primero el identificador del viaje
    # para bloquear viaje y reserva en ese orden.

    reserva_previa = (
        ReservaViajeProgramado.objects
        .filter(
            pk=reserva_id,
            pasajero=pasajero,
        )
        .values(
            "viaje_id",
        )
        .first()
    )

    if reserva_previa is None:
        raise ValidationError(
            "La reserva no existe "
            "o no pertenece a tu cuenta."
        )

    viaje = (
        ViajeProgramado.objects
        .select_for_update()
        .get(
            pk=reserva_previa["viaje_id"],
        )
    )

    try:
        reserva = (
            ReservaViajeProgramado.objects
            .select_for_update()
            .get(
                pk=reserva_id,
                viaje=viaje,
                pasajero=pasajero,
            )
        )

    except ReservaViajeProgramado.DoesNotExist:
        raise ValidationError(
            "La reserva no existe."
        )

    if reserva.pasajero_id != pasajero.id:
        raise ValidationError(
            "Esta reserva no pertenece "
            "a tu cuenta."
        )

    if (
        reserva.estado
        != ReservaViajeProgramado.ESTADO_CONFIRMADA
    ):
        raise ValidationError(
            "La reserva ya no puede "
            "cancelarse."
        )

    if viaje.estado in [
        ViajeProgramado.ESTADO_EN_CURSO,
        ViajeProgramado.ESTADO_COMPLETADO,
    ]:
        raise ValidationError(
            "No puedes cancelar una reserva "
            "cuando el viaje ya inició."
        )

    ahora = timezone.now()

    reserva.estado = (
        ReservaViajeProgramado.ESTADO_CANCELADA
    )

    reserva.motivo_cancelacion = (
        motivo.strip()
    )

    reserva.cancelado_por = (
        ReservaViajeProgramado
        .CANCELADO_POR_PASAJERO
    )

    reserva.fecha_cancelacion = ahora

    reserva.save(
        update_fields=[
            "estado",
            "motivo_cancelacion",
            "cancelado_por",
            "fecha_cancelacion",
            "fecha_actualizacion",
        ]
    )

    if viaje.estado != ViajeProgramado.ESTADO_CANCELADO:

        viaje.asientos_disponibles = min(
            viaje.asientos_disponibles
            + reserva.cantidad_asientos,
            viaje.asientos_totales,
        )

        viaje.estado = (
            ViajeProgramado.ESTADO_PUBLICADO
        )

        viaje.save(
            update_fields=[
                "asientos_disponibles",
                "estado",
                "fecha_actualizacion",
            ]
        )

    return reserva


# ==========================================
# CANCELAR VIAJE PROGRAMADO
# ==========================================

@transaction.atomic
def cancelar_viaje_programado(
    *,
    viaje_id,
    conductor,
    motivo,
):
    bloquear_cuenta_conductor(
        conductor
    )

    try:
        viaje = (
            ViajeProgramado.objects
            .select_for_update()
            .get(
                pk=viaje_id,
            )
        )

    except ViajeProgramado.DoesNotExist:
        raise ValidationError(
            "El viaje programado no existe."
        )

    if viaje.conductor_id != conductor.id:
        raise ValidationError(
            "Este viaje no pertenece "
            "a tu cuenta."
        )

    if viaje.estado in [
        ViajeProgramado.ESTADO_EN_CURSO,
        ViajeProgramado.ESTADO_COMPLETADO,
        ViajeProgramado.ESTADO_CANCELADO,
    ]:
        raise ValidationError(
            "Este viaje ya no puede "
            "cancelarse."
        )

    ahora = timezone.now()

    viaje.estado = (
        ViajeProgramado.ESTADO_CANCELADO
    )

    viaje.motivo_cancelacion = (
        motivo.strip()
    )

    viaje.fecha_cancelacion = ahora

    viaje.asientos_disponibles = 0

    viaje.save(
        update_fields=[
            "estado",
            "motivo_cancelacion",
            "fecha_cancelacion",
            "asientos_disponibles",
            "fecha_actualizacion",
        ]
    )

    ReservaViajeProgramado.objects.filter(
        viaje=viaje,
        estado=(
            ReservaViajeProgramado
            .ESTADO_CONFIRMADA
        ),
    ).update(
        estado=(
            ReservaViajeProgramado
            .ESTADO_CANCELADA
        ),

        cancelado_por=(
            ReservaViajeProgramado
            .CANCELADO_POR_CONDUCTOR
        ),

        motivo_cancelacion=(
            motivo.strip()
        ),

        fecha_cancelacion=ahora,

        fecha_actualizacion=ahora,
    )

    return viaje


# ==========================================
# INICIAR VIAJE PROGRAMADO
# ==========================================

@transaction.atomic
def iniciar_viaje_programado(
    *,
    viaje_id,
    conductor,
):
    bloquear_cuenta_conductor(
        conductor
    )

    try:
        viaje = (
            ViajeProgramado.objects
            .select_for_update()
            .get(
                pk=viaje_id,
            )
        )

    except ViajeProgramado.DoesNotExist:
        raise ValidationError(
            "El viaje programado no existe."
        )

    if viaje.conductor_id != conductor.id:
        raise ValidationError(
            "Este viaje no pertenece "
            "a tu cuenta."
        )

    if viaje.estado not in [
        ViajeProgramado.ESTADO_PUBLICADO,
        ViajeProgramado.ESTADO_COMPLETO,
    ]:
        raise ValidationError(
            "Este viaje no puede iniciarse."
        )

    viaje.estado = (
        ViajeProgramado.ESTADO_EN_CURSO
    )

    viaje.fecha_inicio = timezone.now()

    viaje.save(
        update_fields=[
            "estado",
            "fecha_inicio",
            "fecha_actualizacion",
        ]
    )

    return viaje


# ==========================================
# COMPLETAR VIAJE PROGRAMADO
# ==========================================

@transaction.atomic
def completar_viaje_programado(
    *,
    viaje_id,
    conductor,
):
    bloquear_cuenta_conductor(
        conductor
    )

    try:
        viaje = (
            ViajeProgramado.objects
            .select_for_update()
            .get(
                pk=viaje_id,
            )
        )

    except ViajeProgramado.DoesNotExist:
        raise ValidationError(
            "El viaje programado no existe."
        )

    if viaje.conductor_id != conductor.id:
        raise ValidationError(
            "Este viaje no pertenece "
            "a tu cuenta."
        )

    if viaje.estado != ViajeProgramado.ESTADO_EN_CURSO:
        raise ValidationError(
            "El viaje debe estar en curso "
            "para poder completarlo."
        )

    ahora = timezone.now()

    viaje.estado = (
        ViajeProgramado.ESTADO_COMPLETADO
    )

    viaje.fecha_completado = ahora

    viaje.asientos_disponibles = 0

    viaje.save(
        update_fields=[
            "estado",
            "fecha_completado",
            "asientos_disponibles",
            "fecha_actualizacion",
        ]
    )

    ReservaViajeProgramado.objects.filter(
        viaje=viaje,

        estado=(
            ReservaViajeProgramado
            .ESTADO_CONFIRMADA
        ),
    ).update(
        estado=(
            ReservaViajeProgramado
            .ESTADO_COMPLETADA
        ),

        fecha_completado=ahora,

        fecha_actualizacion=ahora,
    )

    return viaje