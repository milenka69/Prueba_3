"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
import re

from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve
from pasteleria import api_views, views
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.catalogo, name='catalogo'),
    path('producto/<int:producto_id>/', views.detalle, name='detalle'),
    path('producto/<int:producto_id>/encargar/', views.encargar, name='encargar'),
    path('encargo/<int:encargo_id>/comprobante/', views.comprobante, name='comprobante'),
    path('registro/', views.registro, name='registro'),
    path('inicio_sesion/', views.inicio_sesion, name = 'inicio_sesion'),
    path('cerrar_sesion/', views.cerrar_sesion, name='cerrar_sesion'),
    path('mis_encargos/', views.mis_encargos, name='mis_encargos'),
    path('api/lineas/', api_views.LineaListAPIView.as_view(), name='api_lineas'),
    path('api/productos/', api_views.ProductoListAPIView.as_view(), name='api_productos'),
    path('api/productos/<int:pk>/', api_views.ProductoDetailAPIView.as_view(), name='api_producto_detalle'),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/encargos/', api_views.EncargoListCreateAPIView.as_view(), name='api_encargos'),
    path('api/encargos/<int:pk>/', api_views.EncargoDetailAPIView.as_view(), name='api_encargo_detalle'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += [
        re_path(
            rf'^{re.escape(settings.MEDIA_URL.lstrip("/"))}(?P<path>.*)$',
            serve,
            {'document_root': settings.MEDIA_ROOT},
        ),
    ]
