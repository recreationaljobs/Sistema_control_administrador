"""Vistas de pagos de viajes."""

from django.conf import settings
from django.db import transaction

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from rest_framework import status

from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)

from rest_framework.permissions import (
    IsAuthenticated,
)

from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cuentas.permissions_modos import (
    EsModoConductor,
    validar_cuenta_zenda,
)

from apps.cuentas.seguridad_modos import (
    bloquear_cuenta_modo,
)

from apps.viajes.models import PagoViaje

from apps.viajes.pagos_services import (
    confirmar_pago_efectivo,
)

from .pagos_serializers import (
    PagoViajeSerializer,
)


# ==========================================
# CONSULTAR PAGO DEL VIAJE
# ==========================================

class ConsultarPagoViajeView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
        viaje_id,
    ):
        usuario = validar_cuenta_zenda(
            request.user
        )

        try:
            pago = (
                PagoViaje.objects
                .select_related(
                    "viaje",
                    "viaje__pasajero",
                    "viaje__conductor",
                )
                .get(
                    viaje_id=viaje_id
                )
            )

        except PagoViaje.DoesNotExist:
            raise NotFound(
                "El viaje no tiene un pago."
            )

        viaje = pago.viaje

        modo = usuario.modo_zenda_actual

        es_pasajero = (
            modo == "pasajero"
            and viaje.pasajero.usuario_id
            == usuario.pk
        )

        es_conductor = (
            modo == "taxista"
            and viaje.conductor_id is not None
            and viaje.conductor.usuario_id
            == usuario.pk
        )

        if not (
            es_pasajero
            or es_conductor
        ):
            raise PermissionDenied(
                "No tienes permiso para consultar "
                "este pago en el modo actual."
            )

        return Response(
            PagoViajeSerializer(pago).data,
            status=status.HTTP_200_OK,
        )


# ==========================================
# CONFIRMAR PAGO EN EFECTIVO
# ==========================================

class ConfirmarPagoEfectivoView(APIView):
    permission_classes = [
        IsAuthenticated,
        EsModoConductor,
    ]

    def post(
        self,
        request,
        viaje_id,
    ):
        try:

            with transaction.atomic():

                usuario = bloquear_cuenta_modo(
                    request.user.pk,
                    "taxista",
                )

                tiene_permiso = (
                    PagoViaje.objects
                    .filter(
                        viaje_id=viaje_id,
                        viaje__conductor__usuario_id=(
                            usuario.pk
                        ),
                    )
                    .exists()
                )

                if not tiene_permiso:
                    raise PermissionDenied(
                        "Este pago no pertenece "
                        "a tus viajes como conductor."
                    )

                pago, actualizado = (
                    confirmar_pago_efectivo(
                        viaje_id=viaje_id,
                        usuario=usuario,
                    )
                )

        except DjangoValidationError as error:
            raise ValidationError(
                error.messages
            )

        return Response(
            {
                "mensaje": (
                    "Pago en efectivo confirmado."
                    if actualizado
                    else (
                        "El pago ya estaba "
                        "confirmado."
                    )
                ),

                "actualizado": actualizado,

                "pago": (
                    PagoViajeSerializer(
                        pago
                    ).data
                ),
            },

            status=status.HTTP_200_OK,
        )


# ==========================================
# CONFIGURACION DE PAGOS
# ==========================================

class ConfiguracionPagosView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):

        tarjeta_habilitada = getattr(
            settings,
            "PAGOS_TARJETA_HABILITADOS",
            False,
        )

        return Response(
            {
                "moneda": "NIO",

                "metodos": [
                    {
                        "codigo": "efectivo",
                        "nombre": "Efectivo",
                        "habilitado": True,
                    },
                    {
                        "codigo": "tarjeta",
                        "nombre": "Tarjeta",
                        "habilitado": (
                            tarjeta_habilitada
                        ),
                    },
                ],
            },

            status=status.HTTP_200_OK,
        )