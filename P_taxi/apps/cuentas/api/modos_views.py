from django.db import (
    transaction,
    IntegrityError,
)

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from rest_framework.throttling import SimpleRateThrottle
from rest_framework import status

from rest_framework.exceptions import (
    ValidationError,
)

from rest_framework.permissions import (
    IsAuthenticated,
)

from rest_framework.parsers import (
    JSONParser,
    MultiPartParser,
    FormParser,
)

from rest_framework.response import Response

from rest_framework.throttling import (
    SimpleRateThrottle,
)

from rest_framework.views import APIView

from App_taxi.models import Usuario

from ..services_modos import (
    es_cuenta_zenda,
    obtener_modos_zenda,
)

from .modos_serializers import (
    HabilitarConductorSerializer,
)

from ..services_modos import (
    cambiar_modo_zenda,
    obtener_motivo_bloqueo_cambio_modo,
)

from .modos_serializers import (
    CambiarModoSerializer,
)

# ==============================================
# CONSULTAR MODOS
# ==============================================

class ModosZendaView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    def get(self, request):
        usuario = request.user

        if not es_cuenta_zenda(usuario):
            return Response(
                {
                    "detail": (
                        "Esta cuenta no está "
                        "habilitada para Zenda."
                    ),
                },

                status=status.HTTP_403_FORBIDDEN,
            )

        datos = obtener_modos_zenda(
            usuario
        )

        motivo = (
            obtener_motivo_bloqueo_cambio_modo(
                usuario
            )
        )

        datos["puede_cambiar_modo"] = (
            motivo is None
        )

        datos["motivo_bloqueo_cambio"] = (
            motivo
        )

        return Response(
            datos,

            status=status.HTTP_200_OK,
        )
# ==============================================
# LIMITE DE REGISTROS DE CONDUCTOR
# ==============================================

class HabilitarConductorThrottle(SimpleRateThrottle):
    scope = "habilitar_conductor"

    def get_rate(self):
        return "5/hour"

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None

        return self.cache_format % {
            "scope": self.scope,
            "ident": str(request.user.pk),
        }
# ==============================================
# HABILITAR PERFIL DE CONDUCTOR
# ==============================================

class HabilitarConductorView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    throttle_classes = [
        HabilitarConductorThrottle,
    ]

    parser_classes = [
        JSONParser,
        MultiPartParser,
        FormParser,
    ]

    def post(self, request):
        if not es_cuenta_zenda(request.user):
            return Response(
                {
                    "detail": (
                        "Esta cuenta no puede "
                        "registrarse como conductor."
                    ),
                },

                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            with transaction.atomic():
                usuario = (
                    Usuario.objects
                    .select_for_update()
                    .get(pk=request.user.pk)
                )

                if not es_cuenta_zenda(usuario):
                    return Response(
                        {
                            "detail": (
                                "Cuenta no habilitada."
                            ),
                        },

                        status=(
                            status.HTTP_403_FORBIDDEN
                        ),
                    )

                serializer = (
                    HabilitarConductorSerializer(
                        data=request.data,

                        context={
                            "request": request,
                        },
                    )
                )

                serializer.is_valid(
                    raise_exception=True,
                )

                conductor = serializer.save()

                vehiculo = (
                    conductor.vehiculo_registrado
                )

                asignacion = (
                    conductor.asignacion_registrada
                )

                return Response(
                    {
                        "mensaje": (
                            "Tu perfil de conductor "
                            "fue creado y aprobado "
                            "correctamente."
                        ),

                        "usuario_id": usuario.pk,

                        "modo_actual": (
                            usuario.modo_zenda_actual
                        ),

                        "conductor": {
                            "id": conductor.pk,

                            "activo": conductor.activo,

                            "estado_verificacion": (
                                conductor
                                .estado_verificacion
                            ),
                        },

                        "vehiculo": {
                            "id": vehiculo.pk,

                            "placa": vehiculo.placa,

                            "marca": vehiculo.marca,

                            "modelo": vehiculo.modelo,

                            "anio": vehiculo.anio,

                            "estado_verificacion": (
                                vehiculo
                                .estado_verificacion
                            ),
                        },

                        "asignacion": {
                            "id": asignacion.pk,

                            "activa": asignacion.activa,
                        },

                        "modos": (
                            obtener_modos_zenda(
                                usuario
                            )
                        ),
                    },

                    status=status.HTTP_201_CREATED,
                )

        except DjangoValidationError as error:
            raise ValidationError({
                "detail": (
                    error.messages[0]
                    if error.messages
                    else str(error)
                ),
            })

        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "No fue posible registrar "
                        "el perfil. Comprueba que "
                        "la información del conductor "
                        "y del vehículo no esté "
                        "registrada previamente."
                    ),
                },

                status=status.HTTP_409_CONFLICT,
            )

class CambiarModoThrottle(SimpleRateThrottle):
    scope = "cambiar_modo_zenda"

    def get_rate(self):
        return "15/minute"

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None

        return self.cache_format % {
            "scope": self.scope,
            "ident": str(request.user.pk),
        }


class CambiarModoZendaView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    throttle_classes = [
        CambiarModoThrottle,
    ]

    def post(self, request):
        serializer = CambiarModoSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        modo = serializer.validated_data[
            "modo"
        ]

        try:
            usuario = cambiar_modo_zenda(
                usuario=request.user,
                modo=modo,
            )

        except DjangoValidationError as error:
            raise ValidationError({
                "detail": (
                    error.messages[0]
                    if error.messages
                    else str(error)
                ),
            })

        informacion = obtener_modos_zenda(
            usuario
        )

        return Response(
            {
                "mensaje": (
                    "Modo cambiado correctamente."
                ),

                "usuario_id": usuario.pk,

                "modo_actual": (
                    usuario.modo_zenda_actual
                ),

                "rol_original": (
                    usuario.rol.codigo
                    if usuario.rol_id
                    else None
                ),

                "modos_disponibles": (
                    informacion[
                        "modos_disponibles"
                    ]
                ),
            },

            status=status.HTTP_200_OK,
        )