from hashlib import sha256
from typing import Any

from django.db import transaction
from ipware import get_client_ip
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.status import HTTP_400_BAD_REQUEST, HTTP_201_CREATED
from django.conf import settings
from django.core.cache import cache

from .serializers import MessageSerializer, BanSerializer, PosterSerializer, ApplicantSerializer

def fetch_ip(request):
    ip, _ = get_client_ip(request,
                          request_header_order=[
                              'HTTP_CF_CONNECTING_IP',
                              'HtTP_TRUE_CLIENT_IP',
                              'HTTP_X_FORWARDED_FOR',
                              'REMOTE_ADDR'
                          ])
    return ip

# ugly repetitive code again

def create_message(request: Request):
    ip = fetch_ip(request)
    tripcode = get_tripcode(request.data.get("tripcode"))
    serializer = MessageSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        serializer.save(ip=ip, tripcode=tripcode)
    return Response({"message": "Message succesfully created"}, status=HTTP_201_CREATED)

def create_applicant(request: Request):
    ip = fetch_ip(request)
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

def get_tripcode(value: str):
    if value:
        if settings.TRIPCODE_BYPASS is not None:
            if str(settings.TRIPCODE_BYPASS) in value:
                return value.split('##')[1]
    return sha256(value.encode("ascii")).hexdigest()[:8] if value and len(value) > 0 else value

def is_cached(key: str) -> bool:
    if cache.get(key) is not None:
        return True
    return False

def cache_item(key: str, val: Any, time: float):
    cache.set(key, val, time)