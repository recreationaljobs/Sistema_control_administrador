"""
URL configuration for P_taxi project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin # pyright: ignore[reportMissingModuleSource]
from django.urls import include, path # pyright: ignore[reportMissingModuleSource]


urlpatterns = [
    path("admin/", admin.site.urls),

    # API administrativa
    path("api/", include("App_taxi.api.urls")),

    # API móvil Zenda
    path("api/v1/", include("apps.urls"),
    ),
    path("api/v1/viajes-programados/", include("apps.viajes_programados.urls"),
),
]


# Solo para desarrollo local.
# En producción las imágenes las servirá Nginx.
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )