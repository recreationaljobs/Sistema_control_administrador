from django.urls import path

from rest_framework.routers import (
    DefaultRouter,
)

from .views import (
    RegistrarVehiculoPropioView,
    TipoVehiculoViewSet,
    MiVehiculoView,
)


app_name = "flota"

router = DefaultRouter()

router.register(
    "tipos-vehiculo",
    TipoVehiculoViewSet,
    basename="tipos-vehiculo",
)

urlpatterns = [
    path(
        "vehiculos/registro-propio/",
        RegistrarVehiculoPropioView.as_view(),
        name="registro-vehiculo-propio",
    ),

    path(
        "vehiculos/mi-vehiculo/",
        MiVehiculoView.as_view(),
        name="mi-vehiculo",
    ),
]

urlpatterns += router.urls