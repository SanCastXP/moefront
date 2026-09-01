from hashlib import sha256
from typing import Any

from django.db import transaction
from django.utils import timezone
from ipware import get_client_ip
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.status import HTTP_400_BAD_REQUEST, HTTP_201_CREATED
from django.conf import settings
from django.core.cache import cache

from .serializers import MessageSerializer, BanSerializer, PosterSerializer, ApplicantSerializer
from .models import Ban
from .turnstile import verify_turnstile

def fetch_ip(request):
    ip, _ = get_client_ip(request,
                          request_header_order=[
                              'HTTP_CF_CONNECTING_IP',
                              'HTTP_TRUE_CLIENT_IP',
                              'HTTP_X_FORWARDED_FOR',
                              'REMOTE_ADDR'
                          ])
    return ip

def is_banned(ip) -> bool:
    return bool(ip) and Ban.objects.filter(ip=ip, until__gt=timezone.now()).exists()

# ugly repetitive code again

def create_message(request: Request):
    ip = fetch_ip(request)
    data = request.data.copy()
    tripcode = get_tripcode(data.get("tripcode"))
    data["tripcode"] = tripcode
    serializer = MessageSerializer(data=data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        serializer.save(ip=ip, tripcode=tripcode)
    return Response({"message": "Message succesfully created"}, status=HTTP_201_CREATED)

def create_applicant(request: Request):
    ip = fetch_ip(request)
    secret = getattr(settings, "TURNSTILE_SECRET_KEY", "") or ""
    if secret:
        token = request.data.get("turnstile_token", "")
        if not token or not verify_turnstile(token, secret, remote_ip=ip):
            return Response({"detail": "Invalid or missing Turnstile token."}, status=HTTP_400_BAD_REQUEST)
    serializer = ApplicantSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        serializer.save(ip=ip)
    return Response({"message": "Applicant succesfully created"}, status=HTTP_201_CREATED)

def create_ban(request: Request):
    serializer = BanSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        serializer.save()
    return Response({"message": "Ban succesfully created"}, status=HTTP_201_CREATED)

def create_poster(request: Request):
    serializer = PosterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        serializer.save()
    return Response({"message": "Poster succesfully created"}, status=HTTP_201_CREATED)

def get_tripcode(value: str) -> str:
    value = value or ""
    bypass = getattr(settings, "TRIPCODE_BYPASS", "") or ""
    if bypass and "##" in value:
        return value.split("##", 1)[1]
    return sha256(value.encode("ascii")).hexdigest()[:8] if value else ""

def is_cached(key: str) -> bool:
    if cache.get(key) is not None:
        return True
    return False

def cache_item(key: str, val: Any, time: float):
    cache.set(key, val, time)