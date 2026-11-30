"""Vistas de calificaciones."""

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from django.db import transaction

from django.db.models import (
    Avg,
    Count,
)

from rest_framework import status

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from rest_framework.permissions import (
    IsAuthenticated,
)

from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cuentas.permissions_modos import (
    validar_cuenta_zenda,
    obtener_pasajero_zenda,
    obtener_conductor_zenda,
)

from apps.cuentas.seguridad_modos import (
    bloquear_cuenta_modo,
)

from apps.viajes.calificaciones_services import (
    calificar_viaje,
)

from apps.viajes.models import (
    CalificacionViaje,
    Viaje,
)

from .calificaciones_serializers import (
    CalificacionViajeSerializer,
    CrearCalificacionSerializer,
)


# ==========================================
# CALIFICAR VIAJE
# ==========================================

class CalificarViajeView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    def post(
        self,
        request,
        viaje_id,
    ):
        usuario = validar_cuenta_zenda(
            request.user
        )

        modo = usuario.modo_zenda_actual

        entrada = CrearCalificacionSerializer(
            data=request.data
        )

        entrada.is_valid(
            raise_exception=True
        )

        try:

            with transaction.atomic():

                usuario = bloquear_cuenta_modo(
                    usuario.pk,
                    modo,
                )

                # ==================================
                # VALIDAR PERFIL PASAJERO
                # ==================================

                if modo == "pasajero":

                    pasajero = (
                        obtener_pasajero_zenda(
                            usuario
                        )
                    )

                    tiene_permiso = (
                        Viaje.objects
                        .filter(
                            pk=viaje_id,
                            pasajero=pasajero,
                        )
                        .exists()
                    )

                # ==================================
                # VALIDAR PERFIL CONDUCTOR
                # ==================================

                elif modo == "taxista":

                    conductor = (
                        obtener_conductor_zenda(
                            usuario
                        )
                    )

                    tiene_permiso = (
                        Viaje.objects
                        .filter(
                            pk=viaje_id,
                            conductor=conductor,
                        )
                        .exists()
                    )

                else:

                    tiene_permiso = False

                if not tiene_permiso:
                    raise PermissionDenied(
                        "No puedes calificar este viaje "
                        "desde el modo actual."
                    )

                # ==================================
                # REGISTRAR CALIFICACION
                # ==================================

                calificacion = calificar_viaje(
                    viaje_id=viaje_id,

                    usuario=usuario,

                    puntuacion=(
                        entrada.validated_data[
                            "puntuacion"
                        ]
                    ),

                    comentario=(
                        entrada.validated_data.get(
                            "comentario",
                            "",
                        )
                    ),
                )

        except DjangoValidationError as error:
            raise ValidationError(
                error.messages
            )

        return Response(
            {
                "mensaje": (
                    "La calificación fue registrada "
                    "correctamente."
                ),

                "calificacion": (
                    CalificacionViajeSerializer(
                        calificacion
                    ).data
                ),
            },

            status=status.HTTP_201_CREATED,
        )


# ==========================================
# RESUMEN DE CALIFICACIONES
# ==========================================

class MiResumenCalificacionesView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        usuario = validar_cuenta_zenda(
            request.user
        )

        modo = usuario.modo_zenda_actual

        # ======================================
        # CALIFICACIONES COMO CONDUCTOR
        # ======================================

        if modo == "taxista":

            obtener_conductor_zenda(
                usuario
            )

            tipo_calificacion = (
                CalificacionViaje
                .PASAJERO_A_CONDUCTOR
            )

        # ======================================
        # CALIFICACIONES COMO PASAJERO
        # ======================================

        elif modo == "pasajero":

            obtener_pasajero_zenda(
                usuario
            )

            tipo_calificacion = (
                CalificacionViaje
                .CONDUCTOR_A_PASAJERO
            )

        else:

            raise PermissionDenied(
                "La cuenta no tiene "
                "un modo Zenda válido."
            )

        # ======================================
        # CONSULTAR CALIFICACIONES
        # ======================================

        calificaciones = (
            CalificacionViaje.objects
            .filter(
                usuario_evaluado=usuario,

                tipo=tipo_calificacion,
            )
        )

        # ======================================
        # PROMEDIO Y TOTAL
        # ======================================

        resumen = calificaciones.aggregate(
            promedio=Avg("puntuacion"),
            total=Count("id"),
        )

        promedio = resumen["promedio"]

        # ======================================
        # DISTRIBUCION DE ESTRELLAS
        # ======================================

        distribucion_consulta = (
            calificaciones
            .values("puntuacion")
            .annotate(
                cantidad=Count("id")
            )
            .order_by("puntuacion")
        )

        distribucion = {
            "1": 0,
            "2": 0,
            "3": 0,
            "4": 0,
            "5": 0,
        }

        for elemento in distribucion_consulta:

            distribucion[
                str(
                    elemento["puntuacion"]
                )
            ] = elemento["cantidad"]

        # ======================================
        # ULTIMAS RESEÑAS
        # ======================================

        ultimas_calificaciones = (
            calificaciones
            .exclude(
                comentario=""
            )
            .order_by(
                "-fecha_registro"
            )[:10]
        )

        # ======================================
        # RESPUESTA
        # ======================================

        return Response(
            {
                "modo_actual": modo,

                "promedio": (
                    round(float(promedio), 2)
                    if promedio is not None
                    else 0
                ),

                "total_calificaciones": (
                    resumen["total"]
                ),

                "distribucion": distribucion,

                "ultimas_calificaciones": (
                    CalificacionViajeSerializer(
                        ultimas_calificaciones,
                        many=True,
                    ).data
                ),
            },

            status=status.HTTP_200_OK,
        )