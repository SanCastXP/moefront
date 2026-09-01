from hashlib import sha256

from rest_framework import serializers
from .models import Message, Ban, Poster, Applicant
from django.conf import settings

class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "name", "tripcode", "content", "created_at"]
        read_only_fields = ["id", "created_at"]

class BanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ban
        fields = ["id", "ip", "created_at", "until", "reason"]
        read_only_fields = ["id", "created_at"]

class PosterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Poster
        fields = ["id", "created_at", "image", "alt_text"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        image = attrs.get('image') or ''
        if not attrs.get('alt_text'):
            attrs['alt_text'] = image.name[:256]
        return attrs

class ApplicantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Applicant
        fields = ["ip", "email", "mediums", "duration", "join_reason", "origin", "questions", "created_at"]
        read_only_fields = ["ip", "created_at"]