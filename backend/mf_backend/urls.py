"""
URL configuration for mf_backend project.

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
from django.conf import settings
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.static import serve as django_static_serve

urlpatterns = [
    # Django admin moved to /manage/ because the baked Astro frontend owns
    # /admin/ (frontend/src/pages/admin.astro) via WhiteNoise root serving.
    path('manage/', admin.site.urls),
    path('api/', include("api.urls")),
    # Dynamic media (poster uploads). Served by Django's static.serve so the
    # file map is read from disk per request — always fresh, even for files
    # uploaded after boot (WhiteNoise would build the map once at startup).
    re_path(r'^media/(?P<path>.*)$', django_static_serve, {'document_root': settings.MEDIA_ROOT}),
]