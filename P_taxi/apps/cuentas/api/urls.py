from django.urls import path

from .password_views import (
    RestablecerPasswordView,
    SolicitarCodigoPasswordView,
)

from .views import (
    ActivarConductorView,
    RegistroConductorView,
    MiPerfilConductorView,
    FotoPerfilView,
)

from .modos_views import (
    ModosZendaView,
    CambiarModoZendaView,
    HabilitarConductorView,
)


app_name = "cuentas_api"


urlpatterns = [
    # ======================================
    # CONDUCTORES
    # ======================================

    path(
        "conductores/activar/",
        ActivarConductorView.as_view(),
        name="activar-conductor",
    ),

    path(
        "conductores/registro/",
        RegistroConductorView.as_view(),
        name="registro-conductor",
    ),

    path(
        "conductores/mi-perfil/",
        MiPerfilConductorView.as_view(),
        name="mi-perfil-conductor",
    ),

    # ======================================
    # RECUPERACION DE CONTRASEÑA
    # ======================================

    path(
        "password/solicitar/",
        SolicitarCodigoPasswordView.as_view(),
        name="solicitar-codigo-password",
    ),

    path(
        "password/restablecer/",
        RestablecerPasswordView.as_view(),
        name="restablecer-password",
    ),

    # ======================================
    # FOTOGRAFIA DE PERFIL
    # ======================================

    path(
        "perfil/foto/",
        FotoPerfilView.as_view(),
        name="foto-perfil",
    ),

    # ======================================
    # MODOS ZENDA
    # ======================================

    path(
        "modos/",
        ModosZendaView.as_view(),
        name="modos-zenda",
    ),

    path(
        "cambiar-modo/",
        CambiarModoZendaView.as_view(),
        name="cambiar-modo-zenda",
    ),

    path(
        "habilitar-conductor/",
        HabilitarConductorView.as_view(),
        name="habilitar-conductor",
    ),
]