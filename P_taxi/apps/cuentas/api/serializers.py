"""Serializadores de cuentas móviles."""
from datetime import date

from django.contrib.auth.password_validation import ( # pyright: ignore[reportMissingModuleSource]
    validate_password,
)
from django.core.exceptions import ( # pyright: ignore[reportMissingModuleSource]
    ValidationError as DjangoValidationError,
)
from django.db import transaction # pyright: ignore[reportMissingModuleSource]
from django.db.models import Q # pyright: ignore[reportMissingModuleSource]
from rest_framework import serializers # pyright: ignore[reportMissingImports]
from rest_framework.parsers import ( # pyright: ignore[reportMissingImports]
    FormParser,
    MultiPartParser,
)

from App_taxi.models import (
    Conductor,
    Rol,
    Usuario,
    Vehiculo,
)
from apps.flota.models import FotoVehiculo, TipoVehiculo

from ..models import InvitacionConductor


def normalizar_telefono(value):
    telefono_original = str(
        value or ""
    ).strip()

    tiene_prefijo = (
        telefono_original.startswith("+")
    )

    numeros = "".join(
        caracter
        for caracter in telefono_original
        if caracter.isdigit()
    )

    return (
        f"+{numeros}"
        if tiene_prefijo
        else numeros
    )


def normalizar_identificacion(value):
    return "".join(
        caracter.lower()
        for caracter in str(
            value or ""
        )
        if caracter.isalnum()
    )


class ActivarConductorSerializer(
    serializers.Serializer
):
    token_invitacion = serializers.UUIDField()

    telefono = serializers.CharField(
        max_length=20,
    )

    cedula = serializers.CharField(
        max_length=30,
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={
            "input_type": "password",
        },
    )

    confirmar_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={
            "input_type": "password",
        },
    )

    def validate(self, attrs):
        token_invitacion = attrs.get(
            "token_invitacion"
        )

        telefono = normalizar_telefono(
            attrs.get("telefono")
        )

        cedula = normalizar_identificacion(
            attrs.get("cedula")
        )

        if len(
            "".join(
                caracter
                for caracter in telefono
                if caracter.isdigit()
            )
        ) < 8:
            raise serializers.ValidationError(
                {
                    "telefono": (
                        "Debes ingresar un número "
                        "de teléfono válido."
                    )
                }
            )

        if not cedula:
            raise serializers.ValidationError(
                {
                    "cedula": (
                        "Debes ingresar la cédula."
                    )
                }
            )

        try:
            invitacion = (
                InvitacionConductor.objects
                .select_related(
                    "conductor",
                    "conductor__usuario",
                    "conductor__sucursal",
                )
                .get(
                    token=token_invitacion
                )
            )
        except InvitacionConductor.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "token_invitacion": (
                        "El código de invitación "
                        "no es válido."
                    )
                }
            )

        if not invitacion.es_valida:
            raise serializers.ValidationError(
                {
                    "token_invitacion": (
                        "La invitación está vencida, "
                        "utilizada o desactivada."
                    )
                }
            )

        conductor = invitacion.conductor

        if not conductor.activo:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "Este conductor no se "
                        "encuentra activo."
                    )
                }
            )

        if conductor.usuario_id:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "Este conductor ya tiene "
                        "una cuenta vinculada."
                    )
                }
            )

        telefono_conductor = (
            normalizar_telefono(
                conductor.telefono
            )
        )

        cedula_conductor = (
            normalizar_identificacion(
                conductor.cedula
            )
        )

        if (
            not telefono_conductor
            or telefono
            != telefono_conductor
        ):
            raise serializers.ValidationError(
                {
                    "telefono": (
                        "El teléfono no coincide "
                        "con el registro del conductor."
                    )
                }
            )

        if cedula != cedula_conductor:
            raise serializers.ValidationError(
                {
                    "cedula": (
                        "La cédula no coincide "
                        "con el registro del conductor."
                    )
                }
            )

        usuario_existente = (
            Usuario.objects
            .filter(
                Q(username=telefono)
                | Q(telefono=telefono)
            )
            .exists()
        )

        if usuario_existente:
            raise serializers.ValidationError(
                {
                    "telefono": (
                        "Ya existe una cuenta "
                        "registrada con este teléfono."
                    )
                }
            )

        password = attrs.get("password")

        confirmar_password = attrs.get(
            "confirmar_password"
        )

        if password != confirmar_password:
            raise serializers.ValidationError(
                {
                    "confirmar_password": (
                        "Las contraseñas no coinciden."
                    )
                }
            )

        try:
            validate_password(password)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {
                    "password": list(
                        error.messages
                    )
                }
            )

        attrs["telefono"] = telefono
        attrs["invitacion"] = invitacion

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        invitacion_original = (
            validated_data.pop(
                "invitacion"
            )
        )

        token_invitacion = (
            validated_data.pop(
                "token_invitacion"
            )
        )

        password = validated_data.pop(
            "password"
        )

        validated_data.pop(
            "confirmar_password"
        )

        telefono = validated_data.pop(
            "telefono"
        )

        validated_data.pop(
            "cedula"
        )

        invitacion = (
            InvitacionConductor.objects
            .select_for_update()
            .select_related(
                "conductor",
                "conductor__sucursal",
            )
            .get(
                pk=invitacion_original.pk,
                token=token_invitacion,
            )
        )

        if not invitacion.es_valida:
            raise serializers.ValidationError(
                {
                    "token_invitacion": (
                        "La invitación ya no "
                        "está disponible."
                    )
                }
            )

        conductor = invitacion.conductor

        if conductor.usuario_id:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "Este conductor ya tiene "
                        "una cuenta vinculada."
                    )
                }
            )

        try:
            rol_taxista = Rol.objects.get(
                codigo="taxista",
                activo=True,
            )
        except Rol.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "El rol taxista no está "
                        "configurado en el sistema."
                    )
                }
            )

        usuario = Usuario.objects.create_user(
            username=telefono,
            first_name=conductor.nombre,
            last_name=conductor.apellido,
            telefono=telefono,
            rol=rol_taxista,
            sucursal=conductor.sucursal,
            password=password,
            is_active=True,
        )

        conductor.usuario = usuario

        conductor.save(
            update_fields=[
                "usuario",
            ]
        )

        invitacion.marcar_utilizada()

        return conductor
    

class RegistroVehiculoConductorSerializer(
    serializers.Serializer
):
    tipo_vehiculo_id = serializers.PrimaryKeyRelatedField(
        source="tipo_vehiculo",
        queryset=TipoVehiculo.objects.filter(activo=True),
    )
    placa = serializers.CharField(max_length=20)
    marca = serializers.CharField(max_length=50)
    modelo = serializers.CharField(max_length=50)
    anio = serializers.IntegerField(
        min_value=1900,
        max_value=date.today().year + 1,
    )
    color = serializers.CharField(
        max_length=30,
        required=False,
        allow_blank=True,
        default="",
    )
    numero_motor = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    numero_chasis = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    tipo_combustible = serializers.CharField(
        max_length=30,
        required=False,
        allow_blank=True,
        default="",
    )
    kilometraje_actual = serializers.IntegerField(
        min_value=0,
        required=False,
        default=0,
    )

    def validate_placa(self, value):
        placa = (
            str(value)
            .strip()
            .upper()
            .replace(" ", "")
        )

        if not placa:
            raise serializers.ValidationError(
                "La placa es obligatoria."
            )

        if Vehiculo.objects.filter(
            placa__iexact=placa
        ).exists():
            raise serializers.ValidationError(
                "Ya existe un vehículo registrado con esta placa."
            )

        return placa


class RegistroConductorSerializer(
    serializers.Serializer
):
    nombre = serializers.CharField(
        max_length=100,
    )

    apellido = serializers.CharField(
        max_length=100,
    )

    telefono = serializers.CharField(
        max_length=20,
    )

    cedula = serializers.CharField(
        max_length=30,
    )

    email = serializers.EmailField(
        required=False,
        allow_blank=True,
    )

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        trim_whitespace=False,
        style={
            "input_type": "password",
        },
    )

    confirmar_password = (
        serializers.CharField(
            write_only=True,
            min_length=8,
            trim_whitespace=False,
            style={
                "input_type": "password",
            },
        )
    )

    # Se recibe como JSON dentro del multipart.
    vehiculo = serializers.JSONField()

    # =====================================================
    # FOTOS OBLIGATORIAS DEL VEHÍCULO
    # =====================================================

    foto_frontal = serializers.ImageField(
        required=True,
        allow_empty_file=False,
    )

    foto_trasera = serializers.ImageField(
        required=True,
        allow_empty_file=False,
    )

    foto_lateral_izquierdo = (
        serializers.ImageField(
            required=True,
            allow_empty_file=False,
        )
    )

    foto_lateral_derecho = (
        serializers.ImageField(
            required=True,
            allow_empty_file=False,
        )
    )

    foto_interior = serializers.ImageField(
        required=True,
        allow_empty_file=False,
    )

    foto_placa = serializers.ImageField(
        required=True,
        allow_empty_file=False,
    )

    # =====================================================
    # VALIDACIÓN TELÉFONO
    # =====================================================

    def validate_telefono(
        self,
        telefono,
    ):
        telefono = telefono.strip()

        if Usuario.objects.filter(
            username=telefono
        ).exists():
            raise serializers.ValidationError(
                "Ya existe una cuenta registrada "
                "con este teléfono."
            )

        if Conductor.objects.filter(
            telefono=telefono
        ).exists():
            raise serializers.ValidationError(
                "Este conductor ya existe en el "
                "sistema. Debe activar su cuenta "
                "mediante una invitación."
            )

        return telefono

    # =====================================================
    # VALIDACIÓN CÉDULA
    # =====================================================

    def validate_cedula(
        self,
        cedula,
    ):
        cedula = cedula.strip()

        if Conductor.objects.filter(
            cedula__iexact=cedula
        ).exists():
            raise serializers.ValidationError(
                "Esta cédula ya pertenece a un "
                "conductor registrado."
            )

        return cedula

    # =====================================================
    # VALIDACIÓN VEHÍCULO
    # =====================================================

    def validate_vehiculo(
        self,
        value,
    ):
        serializer = (
            RegistroVehiculoConductorSerializer(
                data=value
            )
        )

        serializer.is_valid(
            raise_exception=True
        )

        return serializer.validated_data

    # =====================================================
    # VALIDACIÓN DE IMÁGENES
    # =====================================================

    def _validar_imagen_vehiculo(
        self,
        imagen,
    ):
        # Máximo 5 MB por fotografía.
        max_size = 5 * 1024 * 1024

        if imagen.size > max_size:
            raise serializers.ValidationError(
                "La imagen no puede superar "
                "los 5 MB."
            )

        tipos_permitidos = {
            "image/jpeg",
            "image/png",
            "image/webp",
        }

        content_type = getattr(
            imagen,
            "content_type",
            "",
        )

        if (
            content_type
            not in tipos_permitidos
        ):
            raise serializers.ValidationError(
                "Formato no permitido. "
                "Usa JPG, PNG o WEBP."
            )

        return imagen

    def validate_foto_frontal(
        self,
        value,
    ):
        return (
            self._validar_imagen_vehiculo(
                value
            )
        )

    def validate_foto_trasera(
        self,
        value,
    ):
        return (
            self._validar_imagen_vehiculo(
                value
            )
        )

    def validate_foto_lateral_izquierdo(
        self,
        value,
    ):
        return (
            self._validar_imagen_vehiculo(
                value
            )
        )

    def validate_foto_lateral_derecho(
        self,
        value,
    ):
        return (
            self._validar_imagen_vehiculo(
                value
            )
        )

    def validate_foto_interior(
        self,
        value,
    ):
        return (
            self._validar_imagen_vehiculo(
                value
            )
        )

    def validate_foto_placa(
        self,
        value,
    ):
        return (
            self._validar_imagen_vehiculo(
                value
            )
        )

    # =====================================================
    # VALIDACIÓN GENERAL
    # =====================================================

    def validate(
        self,
        datos,
    ):
        password = datos.get(
            "password"
        )

        confirmar_password = datos.get(
            "confirmar_password"
        )

        if (
            password
            != confirmar_password
        ):
            raise serializers.ValidationError(
                {
                    "confirmar_password": (
                        "Las contraseñas "
                        "no coinciden."
                    )
                }
            )

        try:
            validate_password(
                password
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {
                    "password": list(
                        error.messages
                    )
                }
            )

        return datos

    # =====================================================
    # CREACIÓN
    # =====================================================

    @transaction.atomic
    def create(
        self,
        validated_data,
    ):
        validated_data.pop(
            "confirmar_password"
        )

        password = (
            validated_data.pop(
                "password"
            )
        )

        email = validated_data.pop(
            "email",
            "",
        )

        vehiculo_data = (
            validated_data.pop(
                "vehiculo"
            )
        )

        # =================================================
        # EXTRAER FOTOS
        # =================================================

        foto_frontal = (
            validated_data.pop(
                "foto_frontal"
            )
        )

        foto_trasera = (
            validated_data.pop(
                "foto_trasera"
            )
        )

        foto_lateral_izquierdo = (
            validated_data.pop(
                "foto_lateral_izquierdo"
            )
        )

        foto_lateral_derecho = (
            validated_data.pop(
                "foto_lateral_derecho"
            )
        )

        foto_interior = (
            validated_data.pop(
                "foto_interior"
            )
        )

        foto_placa = (
            validated_data.pop(
                "foto_placa"
            )
        )

        telefono = validated_data[
            "telefono"
        ]

        # =================================================
        # ROL
        # =================================================

        try:
            rol_taxista = Rol.objects.get(
                codigo="taxista",
                activo=True,
            )
        except Rol.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "El rol taxista no está "
                        "configurado en el sistema."
                    )
                }
            )

        # =================================================
        # USUARIO
        # =================================================

        usuario = (
            Usuario.objects.create_user(
                username=telefono,
                password=password,
                first_name=(
                    validated_data[
                        "nombre"
                    ]
                ),
                last_name=(
                    validated_data[
                        "apellido"
                    ]
                ),
                email=email,
                telefono=telefono,
                rol=rol_taxista,
                sucursal=None,
                is_active=True,
                origen_registro=(
                    "zenda_mobile"
                ),
            )
        )

        # =================================================
        # CONDUCTOR
        # =================================================

        conductor = (
            Conductor.objects.create(
                usuario=usuario,
                sucursal=None,
                nombre=validated_data[
                    "nombre"
                ],
                apellido=validated_data[
                    "apellido"
                ],
                telefono=telefono,
                cedula=validated_data[
                    "cedula"
                ],
                estado_verificacion=(
                    "pendiente"
                ),
                activo=False,
                origen_registro=(
                    "zenda_mobile"
                ),
                habilitado_zenda=True,
            )
        )

        # =================================================
        # VEHÍCULO
        # =================================================

        tipo_vehiculo = (
            vehiculo_data.pop(
                "tipo_vehiculo"
            )
        )

        placa = vehiculo_data[
            "placa"
        ]

        vehiculo = (
            Vehiculo.objects.create(
                sucursal=(
                    conductor.sucursal
                ),
                estado=None,
                tipo_vehiculo=(
                    tipo_vehiculo
                ),
                tipo_propiedad=(
                    "conductor"
                ),
                propietario_conductor=(
                    conductor
                ),
                estado_verificacion=(
                    "pendiente"
                ),
                motivo_rechazo="",
                numero=placa,
                placa=placa,
                marca=vehiculo_data[
                    "marca"
                ],
                modelo=vehiculo_data[
                    "modelo"
                ],
                anio=vehiculo_data[
                    "anio"
                ],
                color=vehiculo_data.get(
                    "color",
                    "",
                ),
                numero_motor=(
                    vehiculo_data.get(
                        "numero_motor",
                        "",
                    )
                ),
                numero_chasis=(
                    vehiculo_data.get(
                        "numero_chasis",
                        "",
                    )
                ),
                tipo_combustible=(
                    vehiculo_data.get(
                        "tipo_combustible",
                        "",
                    )
                ),
                kilometraje_actual=(
                    vehiculo_data.get(
                        "kilometraje_actual",
                        0,
                    )
                ),
                origen_registro=(
                    "zenda_mobile"
                ),
            )
        )

        # =================================================
        # FOTOS DE VERIFICACIÓN
        # =================================================

        fotos = [
            (
                FotoVehiculo
                .TIPO_FRONTAL,
                foto_frontal,
            ),
            (
                FotoVehiculo
                .TIPO_TRASERA,
                foto_trasera,
            ),
            (
                FotoVehiculo
                .TIPO_LATERAL_IZQUIERDO,
                foto_lateral_izquierdo,
            ),
            (
                FotoVehiculo
                .TIPO_LATERAL_DERECHO,
                foto_lateral_derecho,
            ),
            (
                FotoVehiculo
                .TIPO_INTERIOR,
                foto_interior,
            ),
            (
                FotoVehiculo
                .TIPO_PLACA,
                foto_placa,
            ),
        ]

        for tipo, imagen in fotos:
            FotoVehiculo.objects.create(
                vehiculo=vehiculo,
                tipo=tipo,
                imagen=imagen,
            )

        # Lo utiliza RegistroConductorView
        # para aprobar automáticamente
        # conductor + vehículo.
        conductor.vehiculo_registrado = (
            vehiculo
        )

        return conductor


class FotoPerfilSerializer(serializers.Serializer):
    foto = serializers.ImageField(
        required=True,
        allow_empty_file=False,
    )

    def validate_foto(self, foto):
        # Máximo 5 MB
        max_size = 5 * 1024 * 1024

        if foto.size > max_size:
            raise serializers.ValidationError(
                "La imagen no puede superar los 5 MB."
            )

        tipos_permitidos = {
            "image/jpeg",
            "image/png",
            "image/webp",
        }

        content_type = getattr(
            foto,
            "content_type",
            "",
        )

        if content_type not in tipos_permitidos:
            raise serializers.ValidationError(
                "Formato no permitido. Usa JPG, PNG o WEBP."
            )

        return foto


class ActualizarPerfilConductorSerializer(
    serializers.Serializer
):
    nombres = serializers.CharField(
        max_length=150,
        required=False,
    )

    apellidos = serializers.CharField(
        max_length=150,
        required=False,
    )

    telefono = serializers.CharField(
        max_length=20,
        required=False,
    )

    email = serializers.EmailField(
        max_length=254,
        required=False,
        allow_blank=True,
    )

    def validate_nombres(self, value):
        value = value.strip()

        if len(value) < 2:
            raise serializers.ValidationError(
                "Ingresa un nombre válido."
            )

        return value

    def validate_apellidos(self, value):
        value = value.strip()

        if len(value) < 2:
            raise serializers.ValidationError(
                "Ingresa un apellido válido."
            )

        return value

    def validate_telefono(self, value):
        from App_taxi.models import Usuario, Conductor
        from django.db.models import Q
        import re

        value = value.strip()

        if not re.fullmatch(
            r"\+?[0-9 ()-]+",
            value,
        ):
            raise serializers.ValidationError(
                "Ingresa un teléfono válido."
            )

        numeros = "".join(
            caracter
            for caracter in value
            if caracter.isdigit()
        )

        if not 8 <= len(numeros) <= 15:
            raise serializers.ValidationError(
                "El teléfono debe tener entre "
                "8 y 15 dígitos."
            )

        telefono = (
            f"+{numeros}"
            if value.startswith("+")
            else numeros
        )

        existe_usuario = (
            Usuario.objects
            .exclude(pk=self.instance.usuario_id)
            .filter(
                Q(username=telefono)
                | Q(telefono=telefono)
            )
            .exists()
        )

        existe_conductor = (
            Conductor.objects
            .exclude(pk=self.instance.pk)
            .filter(telefono=telefono)
            .exists()
        )

        if existe_usuario or existe_conductor:
            raise serializers.ValidationError(
                "Este teléfono ya está registrado."
            )

        return telefono

    def validate_email(self, value):
        from App_taxi.models import Usuario

        email = value.strip().lower()

        if not email:
            return ""

        existe = (
            Usuario.objects
            .exclude(pk=self.instance.usuario_id)
            .filter(email__iexact=email)
            .exists()
        )

        if existe:
            raise serializers.ValidationError(
                "Este correo electrónico "
                "ya está registrado."
            )

        return email

    def update(self, instance, validated_data):
        from App_taxi.models import Usuario, Conductor
        from django.db import transaction

        with transaction.atomic():
            usuario = (
                Usuario.objects
                .select_for_update()
                .get(pk=instance.usuario_id)
            )

            conductor = (
                Conductor.objects
                .select_for_update()
                .get(pk=instance.pk)
            )

            campos_usuario = []
            campos_conductor = []

            # NOMBRES

            if "nombres" in validated_data:
                nombres = validated_data["nombres"]

                usuario.first_name = nombres
                conductor.nombre = nombres

                campos_usuario.append("first_name")
                campos_conductor.append("nombre")

            # APELLIDOS

            if "apellidos" in validated_data:
                apellidos = validated_data["apellidos"]

                usuario.last_name = apellidos
                conductor.apellido = apellidos

                campos_usuario.append("last_name")
                campos_conductor.append("apellido")

            # TELEFONO

            if "telefono" in validated_data:
                telefono = validated_data["telefono"]
                telefono_anterior = usuario.telefono

                # Volver a comprobar duplicados.
                self.validate_telefono(telefono)

                usuario.telefono = telefono
                conductor.telefono = telefono

                campos_usuario.append("telefono")
                campos_conductor.append("telefono")

                # Solo modificar username cuando
                # corresponde al teléfono anterior.

                if usuario.username == telefono_anterior:
                    usuario.username = telefono

                    campos_usuario.append("username")

            # CORREO ELECTRONICO

            if "email" in validated_data:
                email = validated_data["email"]

                self.validate_email(email)

                usuario.email = email

                campos_usuario.append("email")

            # GUARDAR INFORMACION

            if campos_usuario:
                usuario.save(
                    update_fields=campos_usuario,
                )

            if campos_conductor:
                conductor.save(
                    update_fields=campos_conductor,
                )

            conductor.usuario = usuario

            return conductor