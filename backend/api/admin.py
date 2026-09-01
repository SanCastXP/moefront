from django.contrib import admin
from .models import Message, Ban, Poster, Applicant

admin.site.register(Message)
admin.site.register(Ban)
admin.site.register(Poster)
admin.site.register(Applicant)
