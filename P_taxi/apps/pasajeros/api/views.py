"""Vistas de pasajeros."""

from django.db import IntegrityError

from rest_framework import status

from rest_framework.exceptions import NotFound

from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
)

from rest_framework.response import Response

from rest_framework.throttling import (
    SimpleRateThrottle,
    UserRateThrottle,
)

from rest_framework.views import APIView

from ..models import Pasajero

from .serializers import (
    PasajeroSerializer,
    RegistroPasajeroSerializer,
    ActualizarPerfilPasajeroSerializer,
)


# ==========================================
# LIMITE DE REGISTROS
# ==========================================

class RegistroPasajeroThrottle(
    SimpleRateThrottle
):
    scope = "registro_pasajero"

    def get_rate(self):
        return "5/minute"

    def get_cache_key(
        self,
        request,
        view,
    ):
        identificador = self.get_ident(
            request
        )

        return self.cache_format % {
            "scope": self.scope,
            "ident": identificador,
        }


# ==========================================
# LIMITE DE ACTUALIZACIONES
# ==========================================

class ActualizarPerfilPasajeroThrottle(
    UserRateThrottle
):
    scope = "actualizar_perfil_pasajero"

    def get_rate(self):
        return "5/minute"


# ==========================================
# REGISTRO DEL PASAJERO
# ==========================================

class RegistroPasajeroView(APIView):
    permission_classes = [
        AllowAny,
    ]

    authentication_classes = []

    throttle_classes = [
        RegistroPasajeroThrottle,
    ]

    def post(self, request):
        serializer = (
            RegistroPasajeroSerializer(
                data=request.data,
                context={
                    "request": request,
                },
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        pasajero = serializer.save()

        pasajero_data = PasajeroSerializer(
            pasajero,
            context={
                "request": request,
            },
        ).data

        return Response(
            {
                "mensaje": (
                    "La cuenta del pasajero "
                    "fue creada correctamente."
                ),
                "pasajero": pasajero_data,
            },
            status=status.HTTP_201_CREATED,
        )


# ==========================================
# PERFIL DEL PASAJERO
# ==========================================

class MiPerfilPasajeroView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    def get_throttles(self):
        throttles = super().get_throttles()

        if self.request.method == "PATCH":
            throttles.append(
                ActualizarPerfilPasajeroThrottle()
            )

        return throttles

    # ==========================================
    # OBTENER PASAJERO AUTENTICADO
    # ==========================================

    def get_pasajero(
        self,
        usuario,
    ):
        try:
            return (
                Pasajero.objects
                .select_related("usuario")
                .get(usuario=usuario)
            )

        except Pasajero.DoesNotExist:
            raise NotFound(
                "El usuario autenticado no tiene "
                "un perfil de pasajero."
            )

    # ==========================================
    # CONSULTAR PERFIL
    # ==========================================

    def get(self, request):
        pasajero = self.get_pasajero(
            request.user
        )

        serializer = PasajeroSerializer(
            pasajero,
            context={
                "request": request,
            },
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    # ==========================================
    # ACTUALIZAR PERFIL
    # ==========================================

    def patch(self, request):
        pasajero = self.get_pasajero(
            request.user
        )

        if pasajero.estado != Pasajero.ESTADO_ACTIVO:
            return Response(
                {
                    "detail": (
                        "Tu cuenta no está activa. "
                        "Contacta con administración."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = (
            ActualizarPerfilPasajeroSerializer(
                instance=pasajero,
                data=request.data,
                partial=True,
                context={
                    "request": request,
                },
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:
            pasajero = serializer.save()

        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "No fue posible actualizar "
                        "el perfil. Verifica que los "
                        "datos no estén registrados "
                        "en otra cuenta."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        perfil_actualizado = PasajeroSerializer(
            pasajero,
            context={
                "request": request,
            },
        ).data

        return Response(
            {
                "mensaje": (
                    "Tu perfil fue actualizado "
                    "correctamente."
                ),
                "pasajero": perfil_actualizado,
            },
            status=status.HTTP_200_OK,
        )