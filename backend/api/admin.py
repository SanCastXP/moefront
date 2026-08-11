from django.contrib import admin
from .models import Message, Ban, Poster

admin.site.register(Message)
admin.site.register(Ban)
admin.site.register(Poster)
