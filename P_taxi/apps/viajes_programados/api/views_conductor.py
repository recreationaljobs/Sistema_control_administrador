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
    obtener_conductor_autenticado,
)

from ..selectors import (
    obtener_viaje_programado,
    reservas_viaje,
    viajes_programados_conductor,
)

from ..services import (
    cancelar_viaje_programado,
    completar_viaje_programado,
    iniciar_viaje_programado,
    publicar_viaje_programado,
)

from .serializers import (
    CancelarSerializer,
    PasajeroReservaSerializer,
    PublicarViajeProgramadoSerializer,
    ViajeProgramadoSerializer,
)


def _error_django_validation(
    error,
):
    if hasattr(error, "messages"):
        return error.messages

    return [str(error)]


class PublicarViajeProgramadoView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def post(self, request):
        conductor = (
            obtener_conductor_autenticado(
                request.user
            )
        )

        serializer = (
            PublicarViajeProgramadoSerializer(
                data=request.data,
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            viaje = publicar_viaje_programado(
                conductor=conductor,
                **serializer.validated_data,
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
                status=(
                    status
                    .HTTP_400_BAD_REQUEST
                ),
            )

        viaje = obtener_viaje_programado(
            viaje.id
        )

        return Response(
            {
                "mensaje": (
                    "Viaje programado publicado "
                    "correctamente."
                ),
                "viaje": (
                    ViajeProgramadoSerializer(
                        viaje,
                        context={
                            "request": request,
                        },
                    ).data
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class MisViajesProgramadosView(
    APIView
):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):
        conductor = (
            obtener_conductor_autenticado(
                request.user
            )
        )

        viajes = viajes_programados_conductor(
            conductor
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


class ReservasViajeConductorView(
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
        conductor = (
            obtener_conductor_autenticado(
                request.user
            )
        )

        viaje = obtener_viaje_programado(
            viaje_id
        )

        if (
            viaje.conductor_id
            != conductor.id
        ):
            return Response(
                {
                    "detail": (
                        "Este viaje no pertenece "
                        "a tu cuenta."
                    )
                },
                status=(
                    status
                    .HTTP_403_FORBIDDEN
                ),
            )

        reservas = reservas_viaje(
            viaje
        )

        return Response(
            {
                "viaje": (
                    ViajeProgramadoSerializer(
                        viaje,
                        context={
                            "request": request,
                        },
                    ).data
                ),
                "reservas": (
                    PasajeroReservaSerializer(
                        reservas,
                        many=True,
                        context={
                            "request": request,
                        },
                    ).data
                ),
            }
        )


class CancelarViajeProgramadoView(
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
        conductor = (
            obtener_conductor_autenticado(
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
            viaje = cancelar_viaje_programado(
                viaje_id=viaje_id,
                conductor=conductor,
                motivo=(
                    serializer
                    .validated_data["motivo"]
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

        return Response(
            {
                "mensaje": (
                    "Viaje programado cancelado."
                ),
                "viaje": (
                    ViajeProgramadoSerializer(
                        viaje,
                        context={
                            "request": request,
                        },
                    ).data
                ),
            }
        )


class IniciarViajeProgramadoView(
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
        conductor = (
            obtener_conductor_autenticado(
                request.user
            )
        )

        try:
            viaje = iniciar_viaje_programado(
                viaje_id=viaje_id,
                conductor=conductor,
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
                    "Viaje programado iniciado."
                ),
                "viaje": (
                    ViajeProgramadoSerializer(
                        viaje,
                        context={
                            "request": request,
                        },
                    ).data
                ),
            }
        )


class CompletarViajeProgramadoView(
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
        conductor = (
            obtener_conductor_autenticado(
                request.user
            )
        )

        try:
            viaje = (
                completar_viaje_programado(
                    viaje_id=viaje_id,
                    conductor=conductor,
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
                    "Viaje programado "
                    "completado."
                ),
                "viaje": (
                    ViajeProgramadoSerializer(
                        viaje,
                        context={
                            "request": request,
                        },
                    ).data
                ),
            }
        )