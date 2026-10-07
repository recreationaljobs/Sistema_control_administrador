from datetime import datetime

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from rest_framework import status
from rest_framework.permissions import (
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from ..permissions import (
    obtener_pasajero_autenticado,
)

from ..selectors import (
    buscar_viajes_programados,
    obtener_viaje_programado,
    reservas_pasajero,
)

from ..services import (
    cancelar_reserva_programada,
    reservar_viaje_programado,
)

from .serializers import (
    CancelarSerializer,
    ReservarViajeProgramadoSerializer,
    ReservaViajeProgramadoSerializer,
    ViajeProgramadoSerializer,
)


def _error_django_validation(
    error,
):
    if hasattr(error, "messages"):
        return error.messages

    return [str(error)]


class BuscarViajesProgramadosView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):
        obtener_pasajero_autenticado(
            request.user
        )

        origen = request.query_params.get(
            "origen"
        )

        destino = request.query_params.get(
            "destino"
        )

        fecha_texto = (
            request.query_params.get(
                "fecha"
            )
        )

        fecha = None

        if fecha_texto:
            try:
                fecha = (
                    datetime.strptime(
                        fecha_texto,
                        "%Y-%m-%d",
                    ).date()
                )
            except ValueError:
                return Response(
                    {
                        "detail": (
                            "La fecha debe usar "
                            "el formato YYYY-MM-DD."
                        )
                    },
                    status=400,
                )

        viajes = buscar_viajes_programados(
            origen=origen,
            destino=destino,
            fecha=fecha,
        )

        return Response(
            {
                "resultados": (
                    ViajeProgramadoSerializer(
                        viajes,
                        many=True,
                        context={
                            "request": request,
                        },
                    ).data
                )
            }
        )


class DetalleViajeProgramadoView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(
        self,
        request,
        viaje_id,
    ):
        obtener_pasajero_autenticado(
            request.user
        )

        viaje = obtener_viaje_programado(
            viaje_id
        )

        return Response(
            ViajeProgramadoSerializer(
                viaje,
                context={
                    "request": request,
                },
            ).data
        )


class ReservarViajeProgramadoView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def post(
        self,
        request,
        viaje_id,
    ):
        pasajero = (
            obtener_pasajero_autenticado(
                request.user
            )
        )

        serializer = (
            ReservarViajeProgramadoSerializer(
                data=request.data
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            reserva = reservar_viaje_programado(
                viaje_id=viaje_id,
                pasajero=pasajero,
                cantidad_asientos=(
                    serializer
                    .validated_data[
                        "cantidad_asientos"
                    ]
                ),
            )
        except DjangoValidationError as error:
            return Response(
                {
                    "detail": (
                        _error_django_validation(
                            error
                        )
                    )
                },
                status=400,
            )

        reserva = (
            reservas_pasajero(
                pasajero
            )
            .get(
                pk=reserva.id
            )
        )

        return Response(
            {
                "mensaje": (
                    "Reserva confirmada "
                    "correctamente."
                ),
                "reserva": (
                    ReservaViajeProgramadoSerializer(
                        reserva,
                        context={
                            "request": request,
                        },
                    ).data
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class MisReservasProgramadasView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):
        pasajero = (
            obtener_pasajero_autenticado(
                request.user
            )
        )

        reservas = reservas_pasajero(
            pasajero
        )

        return Response(
            {
                "resultados": (
                    ReservaViajeProgramadoSerializer(
                        reservas,
                        many=True,
                        context={
                            "request": request,
                        },
                    ).data
                )
            }
        )


class CancelarReservaProgramadaView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def post(
        self,
        request,
        reserva_id,
    ):
        pasajero = (
            obtener_pasajero_autenticado(
                request.user
            )
        )

        serializer = CancelarSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            reserva = (
                cancelar_reserva_programada(
                    reserva_id=reserva_id,
                    pasajero=pasajero,
                    motivo=(
                        serializer
                        .validated_data["motivo"]
                    ),
                )
            )
        except DjangoValidationError as error:
            return Response(
                {
                    "detail": (
                        _error_django_validation(
                            error
                        )
                    )
                },
                status=400,
            )

        return Response(
            {
                "mensaje": (
                    "Reserva cancelada "
                    "correctamente."
                ),
                "reserva_id": str(
                    reserva.id
                ),
            }
        )