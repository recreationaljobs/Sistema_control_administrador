"""Vistas de flota."""

from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView
from django.db import transaction, IntegrityError

from rest_framework.parsers import (
    JSONParser,
    MultiPartParser,
    FormParser,
)

from App_taxi.models import (
    Conductor,
    Vehiculo,
    AsignacionVehiculo,
)

from .serializers import (
    ActualizarVehiculoPropioSerializer,
    VehiculoPerfilSerializer,
)
from App_taxi.api.permissions import EsAdminSucursalOSuperAdmin

from ..models import TipoVehiculo
from .serializers import (
    RegistroVehiculoPropioSerializer,
    TipoVehiculoSerializer,
)


class TipoVehiculoViewSet(viewsets.ModelViewSet):
    serializer_class = TipoVehiculoSerializer
    queryset = TipoVehiculo.objects.all()
    filterset_fields = [
        "activo",
        "requiere_casco",
        "permite_equipaje",
    ]
    search_fields = [
        "nombre",
        "codigo",
    ]
    ordering_fields = [
        "orden",
        "nombre",
        "capacidad_pasajeros",
    ]
    ordering = [
        "orden",
        "nombre",
    ]

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]

        if self.action in [
            "create",
            "update",
            "partial_update",
            "destroy",
        ]:
            return [EsAdminSucursalOSuperAdmin()]

        return [IsAuthenticated()]


class RegistroVehiculoPropioThrottle(SimpleRateThrottle):
    scope = "registro_vehiculo_propio"

    def get_rate(self):
        return "5/hour"

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None

        return self.cache_format % {
            "scope": self.scope,
            "ident": str(request.user.pk),
        }


class RegistrarVehiculoPropioView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [RegistroVehiculoPropioThrottle]

    def post(self, request):
        serializer = RegistroVehiculoPropioSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        vehiculo = serializer.save()
        conductor = vehiculo.propietario_conductor

        return Response(
            {
                "mensaje": (
                    "El vehículo fue registrado correctamente. "
                    "Se activará con la aprobación del conductor."
                ),
                "vehiculo": {
                    "id": vehiculo.id,
                    "numero": vehiculo.numero,
                    "placa": vehiculo.placa,
                    "marca": vehiculo.marca,
                    "modelo": vehiculo.modelo,
                    "anio": vehiculo.anio,
                    "color": vehiculo.color,
                    "tipo_vehiculo": {
                        "id": vehiculo.tipo_vehiculo_id,
                        "codigo": vehiculo.tipo_vehiculo.codigo,
                        "nombre": vehiculo.tipo_vehiculo.nombre,
                    },
                    "tipo_propiedad": vehiculo.tipo_propiedad,
                    "estado_verificacion": (
                        vehiculo.estado_verificacion
                    ),
                    "sucursal_id": vehiculo.sucursal_id,
                    "propietario_conductor_id": conductor.id,
                },
            },
            status=status.HTTP_201_CREATED,
        )

class MiVehiculoView(APIView):
    permission_classes = [
        IsAuthenticated,
    ]

    parser_classes = [
        JSONParser,
        MultiPartParser,
        FormParser,
    ]

    # ==========================================
    # OBTENER CONDUCTOR
    # ==========================================

    def _obtener_conductor(self, request):
        return (
            Conductor.objects
            .filter(
                usuario=request.user,
            )
            .first()
        )

    # ==========================================
    # OBTENER VEHICULO
    # ==========================================

    def _obtener_vehiculo(self, conductor):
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

        # Si existen varias asignaciones activas,
        # no seleccionar un vehículo arbitrariamente.

        if len(asignaciones) > 1:
            return None

        if len(asignaciones) == 1:
            return asignaciones[0].vehiculo

        # Consultar vehículo propio cuando
        # todavía no tiene una asignación.

        propios = list(
            Vehiculo.objects
            .select_related(
                "tipo_vehiculo",
            )
            .filter(
                propietario_conductor=conductor,
                tipo_propiedad="conductor",
            )
            .exclude(
                estado_verificacion="rechazado",
            )[:2]
        )

        if len(propios) == 1:
            return propios[0]

        return None

    # ==========================================
    # CONSULTAR VEHICULO
    # ==========================================

    def get(self, request):
        conductor = self._obtener_conductor(
            request
        )

        if conductor is None:
            return Response(
                {
                    "detail": (
                        "La cuenta no tiene un "
                        "perfil de conductor."
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        vehiculo = self._obtener_vehiculo(
            conductor
        )

        if vehiculo is None:
            return Response(
                {
                    "vehiculo": None,
                },
                status=status.HTTP_200_OK,
            )

        serializer = VehiculoPerfilSerializer(
            vehiculo,

            context={
                "request": request,
                "conductor": conductor,
            },
        )

        return Response(
            {
                "vehiculo": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    # ==========================================
    # ACTUALIZAR VEHICULO
    # ==========================================

    def patch(self, request):
        try:
            with transaction.atomic():

                # BLOQUEAR CONDUCTOR

                conductor = (
                    Conductor.objects
                    .select_for_update()
                    .filter(
                        usuario=request.user,
                    )
                    .first()
                )

                if conductor is None:
                    return Response(
                        {
                            "detail": (
                                "No tienes un perfil "
                                "de conductor."
                            ),
                        },
                        status=status.HTTP_404_NOT_FOUND,
                    )

                # OBTENER VEHICULO ACTUAL

                vehiculo_actual = (
                    self._obtener_vehiculo(
                        conductor
                    )
                )

                if vehiculo_actual is None:
                    return Response(
                        {
                            "detail": (
                                "No tienes un vehículo "
                                "disponible para editar."
                            ),
                        },
                        status=status.HTTP_404_NOT_FOUND,
                    )

                # BLOQUEAR VEHICULO

                vehiculo = (
                    Vehiculo.objects
                    .select_for_update()
                    .get(
                        pk=vehiculo_actual.pk,
                    )
                )

                # VALIDAR VEHICULO SOLICITADO

                vehiculo_id = (
                    request.query_params.get(
                        "vehiculo_id",
                        "",
                    )
                )

                if str(vehiculo_id) != str(vehiculo.pk):
                    return Response(
                        {
                            "detail": (
                                "El vehículo seleccionado "
                                "ha cambiado. Actualiza tu "
                                "perfil e inténtalo nuevamente."
                            ),
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                # VALIDAR PROPIEDAD Y PERMISOS

                if (
                    not conductor.activo
                    or conductor.estado_verificacion
                    != "aprobado"
                    or vehiculo.tipo_propiedad
                    != "conductor"
                    or vehiculo.propietario_conductor_id
                    != conductor.pk
                    or vehiculo.estado_verificacion
                    == "suspendido"
                ):
                    motivo = (
                        obtener_motivo_bloqueo_edicion_vehiculo(
                            conductor=conductor,
                            vehiculo=vehiculo,
                        )
                    )

                    return Response(
                        {
                            "detail": (
                                motivo
                                or "No tienes permiso "
                                "para modificar este vehículo."
                            ),
                        },
                        status=status.HTTP_403_FORBIDDEN,
                    )

                # VALIDAR VIAJES ACTIVOS
                # Y ASIGNACIONES A TERCEROS

                motivo = (
                    obtener_motivo_bloqueo_edicion_vehiculo(
                        conductor=conductor,
                        vehiculo=vehiculo,
                    )
                )

                if motivo:
                    return Response(
                        {
                            "detail": motivo,
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                # VALIDAR INFORMACION

                serializer = (
                    ActualizarVehiculoPropioSerializer(
                        instance=vehiculo,

                        data=request.data,

                        partial=True,

                        context={
                            "request": request,
                            "conductor": conductor,
                        },
                    )
                )

                serializer.is_valid(
                    raise_exception=True,
                )

                # GUARDAR CAMBIOS

                actualizado = serializer.save()

                # PREPARAR RESPUESTA

                respuesta = VehiculoPerfilSerializer(
                    actualizado,

                    context={
                        "request": request,
                        "conductor": conductor,
                    },
                )

                return Response(
                    {
                        "mensaje": (
                            "Información del vehículo "
                            "guardada correctamente."
                        ),

                        "vehiculo": respuesta.data,
                    },
                    status=status.HTTP_200_OK,
                )

        except Vehiculo.DoesNotExist:
            return Response(
                {
                    "detail": (
                        "El vehículo ya no está disponible."
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        except IntegrityError:
            return Response(
                {
                    "detail": (
                        "No fue posible guardar los datos "
                        "del vehículo. Comprueba que la "
                        "placa no esté registrada."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )