"""Serializadores de pasajeros."""
from django.contrib.auth.password_validation import (
    validate_password,
)
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.db import transaction
from django.db.models import Q
from rest_framework import serializers

from App_taxi.models import Rol, Usuario

from ..models import Pasajero


class PasajeroSerializer(
    serializers.ModelSerializer
):
    usuario_id = serializers.IntegerField(
        source="usuario.id",
        read_only=True,
    )

    nombres = serializers.CharField(
        source="usuario.first_name",
        read_only=True,
    )

    apellidos = serializers.CharField(
        source="usuario.last_name",
        read_only=True,
    )

    telefono = serializers.CharField(
        source="usuario.telefono",
        read_only=True,
    )

    email = serializers.EmailField(
        source="usuario.email",
        read_only=True,
    )

    class Meta:
        model = Pasajero

        fields = [
            "id",
            "usuario_id",
            "nombres",
            "apellidos",
            "telefono",
            "email",
            "foto",
            "estado",
            "calificacion",
            "total_viajes",
            "fecha_registro",
            "fecha_actualizacion",
        ]

        read_only_fields = [
            "id",
            "usuario_id",
            "nombres",
            "apellidos",
            "telefono",
            "email",
            "estado",
            "calificacion",
            "total_viajes",
            "fecha_registro",
            "fecha_actualizacion",
        ]


class RegistroPasajeroSerializer(
    serializers.Serializer
):
    nombres = serializers.CharField(
        max_length=150,
    )

    apellidos = serializers.CharField(
        max_length=150,
    )

    telefono = serializers.CharField(
        max_length=20,
    )

    email = serializers.EmailField(
        required=False,
        allow_blank=True,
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

    def validate_nombres(self, value):
        nombres = value.strip()

        if len(nombres) < 2:
            raise serializers.ValidationError(
                "Debes ingresar un nombre válido."
            )

        return nombres

    def validate_apellidos(self, value):
        apellidos = value.strip()

        if len(apellidos) < 2:
            raise serializers.ValidationError(
                "Debes ingresar un apellido válido."
            )

        return apellidos

    def validate_telefono(self, value):
        telefono_original = value.strip()

        tiene_prefijo = (
            telefono_original.startswith("+")
        )

        numeros = "".join(
            caracter
            for caracter in telefono_original
            if caracter.isdigit()
        )

        if len(numeros) < 8:
            raise serializers.ValidationError(
                "El número de teléfono debe tener "
                "al menos 8 dígitos."
            )

        if len(numeros) > 15:
            raise serializers.ValidationError(
                "El número de teléfono no puede "
                "tener más de 15 dígitos."
            )

        telefono = (
            f"+{numeros}"
            if tiene_prefijo
            else numeros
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
                "Ya existe una cuenta registrada "
                "con este teléfono."
            )

        return telefono

    def validate_email(self, value):
        email = value.strip().lower()

        if not email:
            return ""

        if Usuario.objects.filter(
            email__iexact=email
        ).exists():
            raise serializers.ValidationError(
                "Ya existe una cuenta registrada "
                "con este correo electrónico."
            )

        return email

    def validate(self, attrs):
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

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop(
            "confirmar_password"
        )

        password = validated_data.pop(
            "password"
        )

        nombres = validated_data.pop(
            "nombres"
        )

        apellidos = validated_data.pop(
            "apellidos"
        )

        telefono = validated_data.pop(
            "telefono"
        )

        email = validated_data.pop(
            "email",
            "",
        )

        try:
            rol_pasajero = Rol.objects.get(
                codigo="pasajero",
                activo=True,
            )
        except Rol.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "detail": (
                        "El rol de pasajero no está "
                        "configurado en el sistema."
                    )
                }
            )

        usuario = Usuario.objects.create_user(
            username=telefono,
            first_name=nombres,
            last_name=apellidos,
            telefono=telefono,
            email=email,
            rol=rol_pasajero,
            password=password,
            is_active=True,
        )

        pasajero = Pasajero.objects.create(
            usuario=usuario,
        )

        return pasajero

class ActualizarPerfilPasajeroSerializer(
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
        required=False,
        allow_blank=True,
    )

    

    # ==========================================
    # VALIDAR NOMBRES
    # ==========================================

    def validate_nombres(self, value):
        nombres = value.strip()

        if len(nombres) < 2:
            raise serializers.ValidationError(
                "Debes ingresar un nombre válido."
            )

        return nombres

    # ==========================================
    # VALIDAR APELLIDOS
    # ==========================================

    def validate_apellidos(self, value):
        apellidos = value.strip()

        if len(apellidos) < 2:
            raise serializers.ValidationError(
                "Debes ingresar un apellido válido."
            )

        return apellidos

    # ==========================================
    # VALIDAR TELEFONO
    # ==========================================

    def validate_telefono(self, value):
        usuario = self.instance.usuario

        telefono_original = value.strip()

        if any(
            caracter not in "0123456789+ ()-"
            for caracter in telefono_original
        ):
            raise serializers.ValidationError(
                "Ingresa un número de teléfono válido."
            )

        tiene_prefijo = telefono_original.startswith("+")

        numeros = "".join(
            caracter
            for caracter in telefono_original
            if caracter.isdigit()
        )

        if len(numeros) < 8:
            raise serializers.ValidationError(
                "El número de teléfono debe tener "
                "al menos 8 dígitos."
            )

        if len(numeros) > 15:
            raise serializers.ValidationError(
                "El número de teléfono no puede "
                "tener más de 15 dígitos."
            )

        telefono = (
            f"+{numeros}"
            if tiene_prefijo
            else numeros
        )

        usuario_existente = (
            Usuario.objects
            .exclude(pk=usuario.pk)
            .filter(
                Q(username=telefono)
                | Q(telefono=telefono)
            )
            .exists()
        )

        if usuario_existente:
            raise serializers.ValidationError(
                "Ya existe una cuenta registrada "
                "con este número de teléfono."
            )

        return telefono

    # ==========================================
    # VALIDAR CORREO ELECTRONICO
    # ==========================================

    def validate_email(self, value):
        usuario = self.instance.usuario

        email = value.strip().lower()

        if not email:
            return ""

        email_existente = (
            Usuario.objects
            .exclude(pk=usuario.pk)
            .filter(
                email__iexact=email
            )
            .exists()
        )

        if email_existente:
            raise serializers.ValidationError(
                "Ya existe una cuenta registrada "
                "con este correo electrónico."
            )

        return email

    # ==========================================
    # VALIDACION DE SEGURIDAD
    # ==========================================

    def validate(self, attrs):
        usuario = self.instance.usuario

        cambia_telefono = (
            "telefono" in attrs
            and attrs["telefono"] != usuario.telefono
        )

        cambia_email = (
            "email" in attrs
            and attrs["email"]
            != (usuario.email or "").strip().lower()
        )

        if cambia_telefono or cambia_email:
            password_actual = attrs.get(
                "password_actual"
            )

           

            

        return attrs

    # ==========================================
    # ACTUALIZAR PERFIL
    # ==========================================

    @transaction.atomic
    def update(self, instance, validated_data):
        usuario = (
            Usuario.objects
            .select_for_update()
            .get(pk=instance.usuario_id)
        )

       
        campos_actualizados = []

        if "nombres" in validated_data:
            usuario.first_name = validated_data[
                "nombres"
            ]

            campos_actualizados.append(
                "first_name"
            )

        if "apellidos" in validated_data:
            usuario.last_name = validated_data[
                "apellidos"
            ]

            campos_actualizados.append(
                "last_name"
            )

        if "telefono" in validated_data:
            telefono = validated_data["telefono"]

            telefono_anterior = usuario.telefono

            if telefono != telefono_anterior:
                if (
                    Usuario.objects
                    .exclude(pk=usuario.pk)
                    .filter(
                        Q(username=telefono)
                        | Q(telefono=telefono)
                    )
                    .exists()
                ):
                    raise serializers.ValidationError(
                        {
                            "telefono": (
                                "Este teléfono ya está "
                                "registrado."
                            )
                        }
                    )

                usuario.telefono = telefono

                campos_actualizados.append(
                    "telefono"
                )

                # Mantener el inicio de sesión
                # mediante número de teléfono.

                if usuario.username == telefono_anterior:
                    usuario.username = telefono

                    campos_actualizados.append(
                        "username"
                    )

        if "email" in validated_data:
            email = validated_data["email"]

            if email and (
                Usuario.objects
                .exclude(pk=usuario.pk)
                .filter(email__iexact=email)
                .exists()
            ):
                raise serializers.ValidationError(
                    {
                        "email": (
                            "Este correo electrónico "
                            "ya está registrado."
                        )
                    }
                )

            usuario.email = email

            campos_actualizados.append(
                "email"
            )

        if campos_actualizados:
            usuario.save(
                update_fields=campos_actualizados
            )

            instance.save(
                update_fields=[
                    "fecha_actualizacion",
                ]
            )

        instance.usuario = usuario

        return instance