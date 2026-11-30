from django.db import transaction

from rest_framework import serializers

from App_taxi.models import (
    Usuario,
    Conductor,
    Vehiculo,
)

from apps.flota.models import FotoVehiculo

from App_taxi.verification_services import (
    aprobar_conductor_completo,
)

from .serializers import (
    RegistroConductorSerializer,
)


# ==============================================
# CAMBIAR MODO ZENDA
# ==============================================

class CambiarModoSerializer(
    serializers.Serializer
):
    modo = serializers.ChoiceField(
        choices=[
            "pasajero",
            "taxista",
        ],
    )


# ==============================================
# HABILITAR CONDUCTOR EN CUENTA EXISTENTE
# ==============================================

class HabilitarConductorSerializer(
    RegistroConductorSerializer
):
    # Los datos personales se obtienen
    # directamente de la cuenta autenticada.

    nombre = None
    apellido = None
    telefono = None
    email = None

    # No se crea una nueva contraseña.

    password = None
    confirmar_password = None

    # ==========================================
    # VALIDACIONES GENERALES
    # ==========================================

    def validate(self, attrs):
        request = self.context.get("request")

        usuario = getattr(
            request,
            "user",
            None,
        )

        if (
            not usuario
            or not usuario.is_authenticated
            or not usuario.is_active
        ):
            raise serializers.ValidationError({
                "detail": (
                    "Debes iniciar sesión."
                ),
            })

        if (
            not usuario.rol_id
            or usuario.rol.codigo
            not in ("pasajero", "taxista")
        ):
            raise serializers.ValidationError({
                "detail": (
                    "Esta cuenta no puede utilizar "
                    "los modos de Zenda."
                ),
            })

        if usuario.modo_zenda_actual != "pasajero":
            raise serializers.ValidationError({
                "detail": (
                    "Debes estar en modo pasajero "
                    "para completar este registro."
                ),
            })

        if Conductor.objects.filter(
            usuario=usuario,
        ).exists():
            raise serializers.ValidationError({
                "detail": (
                    "Tu cuenta ya tiene un perfil "
                    "de conductor registrado."
                ),
            })

        nombre = (
            usuario.first_name or ""
        ).strip()

        apellido = (
            usuario.last_name or ""
        ).strip()

        telefono = (
            usuario.telefono or ""
        ).strip()

        if (
            not nombre
            or not apellido
            or not telefono
        ):
            raise serializers.ValidationError({
                "detail": (
                    "Completa tus datos personales "
                    "antes de registrarte como conductor."
                ),
            })

        if (
            len(nombre) > 100
            or len(apellido) > 100
        ):
            raise serializers.ValidationError({
                "detail": (
                    "Los nombres y apellidos no "
                    "pueden superar los 100 caracteres."
                ),
            })

        if Conductor.objects.filter(
            telefono=telefono,
        ).exists():
            raise serializers.ValidationError({
                "telefono": (
                    "Este teléfono pertenece a un "
                    "conductor registrado. Contacta "
                    "con administración."
                ),
            })

        return attrs

    # ==========================================
    # CREAR PERFIL SIN DUPLICAR USUARIO
    # ==========================================

    @transaction.atomic
    def create(self, validated_data):
        usuario = (
            Usuario.objects
            .select_for_update()
            .get(
                pk=self.context["request"].user.pk,
            )
        )

        # Revalidar después de bloquear la cuenta.

        if (
            not usuario.is_active
            or not usuario.rol_id
            or usuario.rol.codigo
            not in ("pasajero", "taxista")
            or usuario.modo_zenda_actual
            != "pasajero"
        ):
            raise serializers.ValidationError({
                "detail": (
                    "La cuenta no está habilitada "
                    "para esta operación."
                ),
            })

        if Conductor.objects.filter(
            usuario=usuario,
        ).exists():
            raise serializers.ValidationError({
                "detail": (
                    "Ya tienes un perfil de conductor."
                ),
            })

        if not (
            usuario.first_name.strip()
            and usuario.last_name.strip()
            and (usuario.telefono or "").strip()
        ):
            raise serializers.ValidationError({
                "detail": (
                    "Completa tus datos personales."
                ),
            })

        cedula = validated_data["cedula"]

        self.validate_cedula(cedula)

        if Conductor.objects.filter(
            telefono=usuario.telefono,
        ).exists():
            raise serializers.ValidationError({
                "telefono": (
                    "Este teléfono ya pertenece "
                    "a un conductor."
                ),
            })

        vehiculo_data = dict(
            validated_data.pop("vehiculo")
        )

        # ======================================
        # FOTOGRAFIAS
        # ======================================

        fotos = [
            (
                FotoVehiculo.TIPO_FRONTAL,
                validated_data.pop(
                    "foto_frontal"
                ),
            ),
            (
                FotoVehiculo.TIPO_TRASERA,
                validated_data.pop(
                    "foto_trasera"
                ),
            ),
            (
                FotoVehiculo.TIPO_LATERAL_IZQUIERDO,
                validated_data.pop(
                    "foto_lateral_izquierdo"
                ),
            ),
            (
                FotoVehiculo.TIPO_LATERAL_DERECHO,
                validated_data.pop(
                    "foto_lateral_derecho"
                ),
            ),
            (
                FotoVehiculo.TIPO_INTERIOR,
                validated_data.pop(
                    "foto_interior"
                ),
            ),
            (
                FotoVehiculo.TIPO_PLACA,
                validated_data.pop(
                    "foto_placa"
                ),
            ),
        ]

        # ======================================
        # CREAR PERFIL DE CONDUCTOR
        # ======================================

        conductor = Conductor.objects.create(
            usuario=usuario,

            sucursal=None,

            nombre=usuario.first_name.strip(),

            apellido=usuario.last_name.strip(),

            telefono=usuario.telefono,

            cedula=cedula,

            estado_verificacion="pendiente",

            activo=False,

            origen_registro="zenda_mobile",

            habilitado_zenda=True,
        )

        # ======================================
        # CREAR VEHICULO
        # ======================================

        tipo_vehiculo = vehiculo_data.pop(
            "tipo_vehiculo"
        )

        placa = vehiculo_data["placa"]

        vehiculo = Vehiculo.objects.create(
            sucursal=conductor.sucursal,

            estado=None,

            tipo_vehiculo=tipo_vehiculo,

            tipo_propiedad="conductor",

            propietario_conductor=conductor,

            estado_verificacion="pendiente",

            motivo_rechazo="",

            numero=placa,

            placa=placa,

            marca=vehiculo_data["marca"],

            modelo=vehiculo_data["modelo"],

            anio=vehiculo_data["anio"],

            color=vehiculo_data.get(
                "color",
                "",
            ),

            numero_motor=vehiculo_data.get(
                "numero_motor",
                "",
            ),

            numero_chasis=vehiculo_data.get(
                "numero_chasis",
                "",
            ),

            tipo_combustible=vehiculo_data.get(
                "tipo_combustible",
                "",
            ),

            kilometraje_actual=vehiculo_data.get(
                "kilometraje_actual",
                0,
            ),

            origen_registro="zenda_mobile",
        )

        # ======================================
        # GUARDAR FOTOGRAFIAS
        # ======================================

        for tipo, imagen in fotos:
            FotoVehiculo.objects.create(
                vehiculo=vehiculo,
                tipo=tipo,
                imagen=imagen,
            )

        # ======================================
        # APROBACION AUTOMATICA
        # ======================================

        conductor, vehiculo, asignacion = (
            aprobar_conductor_completo(
                conductor.pk
            )
        )

        conductor.vehiculo_registrado = vehiculo

        conductor.asignacion_registrada = (
            asignacion
        )

        return conductor