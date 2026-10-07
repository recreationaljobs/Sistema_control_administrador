from django.urls import path

from .api.views_comunes import (
    EstadoViajesProgramadosView,
)

from .api.views_conductor import (
    CancelarViajeProgramadoView,
    CompletarViajeProgramadoView,
    IniciarViajeProgramadoView,
    MisViajesProgramadosView,
    PublicarViajeProgramadoView,
    ReservasViajeConductorView,
)

from .api.views_pasajero import (
    BuscarViajesProgramadosView,
    CancelarReservaProgramadaView,
    DetalleViajeProgramadoView,
    MisReservasProgramadasView,
    ReservarViajeProgramadoView,
)


app_name = "viajes_programados"


urlpatterns = [
    path(
        "estado/",
        EstadoViajesProgramadosView.as_view(),
        name="estado",
    ),

    # Conductor
    path(
        "conductor/publicar/",
        PublicarViajeProgramadoView.as_view(),
        name="conductor-publicar",
    ),

    path(
        "conductor/mis-viajes/",
        MisViajesProgramadosView.as_view(),
        name="conductor-mis-viajes",
    ),

    path(
        "conductor/<uuid:viaje_id>/reservas/",
        ReservasViajeConductorView.as_view(),
        name="conductor-reservas",
    ),

    path(
        "conductor/<uuid:viaje_id>/cancelar/",
        CancelarViajeProgramadoView.as_view(),
        name="conductor-cancelar",
    ),

    path(
        "conductor/<uuid:viaje_id>/iniciar/",
        IniciarViajeProgramadoView.as_view(),
        name="conductor-iniciar",
    ),

    path(
        "conductor/<uuid:viaje_id>/completar/",
        CompletarViajeProgramadoView.as_view(),
        name="conductor-completar",
    ),

    # Pasajero
    path(
        "pasajero/buscar/",
        BuscarViajesProgramadosView.as_view(),
        name="pasajero-buscar",
    ),

    path(
        "pasajero/<uuid:viaje_id>/",
        DetalleViajeProgramadoView.as_view(),
        name="pasajero-detalle",
    ),

    path(
        "pasajero/<uuid:viaje_id>/reservar/",
        ReservarViajeProgramadoView.as_view(),
        name="pasajero-reservar",
    ),

    path(
        "pasajero/mis-reservas/",
        MisReservasProgramadasView.as_view(),
        name="pasajero-mis-reservas",
    ),

    path(
        "pasajero/reservas/<uuid:reserva_id>/cancelar/",
        CancelarReservaProgramadaView.as_view(),
        name="pasajero-cancelar-reserva",
    ),
]