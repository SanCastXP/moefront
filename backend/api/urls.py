from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token
from .views import (
    messages_view, bans_view, posters_view, applicants_view, remove_bans_view, purge_bans_view,
    remove_messages_view, remove_posters_view, purge_messages_view, remove_applicants_view, purge_applicants_view
    )

urlpatterns = [
    path('token/', obtain_auth_token, name='token'),
    path('messages/', messages_view, name='messages'),
    path('messages/remove/', remove_messages_view, name='remove_messages'),
    path('messages/purge/', purge_messages_view, name='purge_messages'),
    path('bans/', bans_view, name='bans'),
    path('bans/remove/', remove_bans_view, name='remove_bans'),
    path('bans/purge/', purge_bans_view, name='purge_bans'),
    path('posters/', posters_view, name='posters'),
    path('posters/remove/', remove_posters_view, name='remove_posters'),
    path('applicants/', applicants_view, name='applicants'),
    path('applicants/remove/', remove_applicants_view, name='remove_applicants'),
    path('applicants/purge/', purge_applicants_view, name='purge_applicants')
]