from django.shortcuts import render
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.decorators import api_view, permission_classes
from rest_framework.status import HTTP_200_OK, HTTP_204_NO_CONTENT, HTTP_400_BAD_REQUEST, HTTP_429_TOO_MANY_REQUESTS, HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.pagination import PageNumberPagination
from .serializers import MessageSerializer, BanSerializer, PosterSerializer, ApplicantSerializer
from .models import Message, Ban, Poster, Applicant
from .tools import create_message, create_ban, create_poster, create_applicant, is_cached, cache_item, fetch_ip, is_banned

# Create your views here.

# this code looks ugly with all the repetitive functions but im lazy

@api_view(["GET", "POST"])
def messages_view(request: Request):
    if request.method == "GET":
        messages = Message.objects.all()

        paginator = PageNumberPagination()
        paginator.page_size = 250

        paginated = paginator.paginate_queryset(messages, request)

        serializer = MessageSerializer(paginated, many=True)

        return paginator.get_paginated_response(serializer.data)
    elif request.method == "POST":
        ip = fetch_ip(request)
        if is_banned(ip):
            return Response(data={"detail": "You are banned from posting."}, status=HTTP_403_FORBIDDEN)
        if not is_cached(ip):
            cache_item(ip, True, 5)
            return create_message(request)
        return Response(data={"detail": "Please wait before sending another request."}, status=HTTP_429_TOO_MANY_REQUESTS)

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def bans_view(request: Request):
    if request.method == "GET":
        bans = Ban.objects.all()

        paginator = PageNumberPagination()
        paginator.page_size = 50

        paginated = paginator.paginate_queryset(bans, request)

        serializer = BanSerializer(paginated, many=True)

        return paginator.get_paginated_response(serializer.data)
    elif request.method == "POST":
        return create_ban(request)

@api_view(["GET", "POST"])
def posters_view(request: Request):
    if request.method == "GET":
        posters = Poster.objects.all()
        paginator = PageNumberPagination()
        paginator.page_size = 100

        paginated = paginator.paginate_queryset(posters, request)

        serializer = PosterSerializer(paginated, many=True)

        return paginator.get_paginated_response(serializer.data)
    elif request.method == "POST":
        if not (request.user.is_authenticated and request.user.is_staff):
            return Response(data={"detail": "You are not allowed to access this resource."}, status=HTTP_401_UNAUTHORIZED)
        return create_poster(request)

@api_view(["GET", "POST"])
def applicants_view(request: Request):
    if request.method == "GET":
        if not (request.user.is_authenticated and request.user.is_staff):
            return Response(data={"detail": "You are not allowed to access this resource."}, status=HTTP_401_UNAUTHORIZED)
        applicants = Applicant.objects.all()
        paginator = PageNumberPagination()
        paginator.page_size = 25

        paginated = paginator.paginate_queryset(applicants, request)

        serializer = ApplicantSerializer(paginated, many=True)

        return paginator.get_paginated_response(serializer.data)

        return Response(serializer.data, status=HTTP_200_OK)
    elif request.method == "POST":
        ip = fetch_ip(request)
        if not is_cached(ip):
            cache_item(ip, True, 10)
            return create_applicant(request)
        return Response(data={"detail": "Please wait before sending another request."}, status=HTTP_429_TOO_MANY_REQUESTS)

@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def remove_posters_view(request: Request):
    posters_ids = request.data.get("ids")
    if posters_ids is None or len(posters_ids) == 0:
        return Response({"detail": "At least one ID is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Poster.objects.filter(id__in=posters_ids)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)

# removes bans based on IDs
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def remove_messages_view(request: Request):
    message_ids = request.data.get("ids")
    if message_ids is None or len(message_ids) == 0:
        return Response({"detail": "At least one ID is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Message.objects.filter(id__in=message_ids)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)

# remove bans based on IPs
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def purge_messages_view(request: Request):
    ips = request.data.get("ips")
    if ips is None or len(ips) == 0:
        return Response({"detail": "At least one IP is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Message.objects.filter(ip__in=ips)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)

# removes bans based on IDs
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def remove_bans_view(request: Request):
    ban_ids = request.data.get("ids")
    if ban_ids is None or len(ban_ids) == 0:
        return Response({"detail": "At least one ID is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Ban.objects.filter(id__in=ban_ids)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)

# remove bans based on IPs
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def purge_bans_view(request: Request):
    ips = request.data.get("ips")
    if ips is None or len(ips) == 0:
        return Response({"detail": "At least one IP is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Ban.objects.filter(ip__in=ips)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)

# removes bans based on IDs
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def remove_applicants_view(request: Request):
    ids = request.data.get("ids")
    if ids is None or len(ids) == 0:
        return Response({"detail": "At least one ID is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Applicant.objects.filter(id__in=ids)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)

# remove bans based on IPs
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsAdminUser])
def purge_applicants_view(request: Request):
    ips = request.data.get("ips")
    if ips is None or len(ips) == 0:
        return Response({"detail": "At least one IP is required."}, status=HTTP_400_BAD_REQUEST)
    
    to_delete = Applicant.objects.filter(ip__in=ips)
    to_delete.delete()
    return Response(status=HTTP_204_NO_CONTENT)