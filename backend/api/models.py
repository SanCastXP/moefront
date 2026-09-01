from django.db import models

class Message(models.Model):
    ip = models.GenericIPAddressField()
    name = models.CharField(max_length=256, default='Anonymous')
    tripcode = models.CharField(max_length=8, blank=True, null=True)
    content = models.TextField(max_length=2500)
    created_at = models.DateTimeField(auto_now_add=True) 

    class Meta:
        ordering = ['-created_at']

class Ban(models.Model):
    ip = models.GenericIPAddressField()
    created_at = models.DateTimeField(auto_now_add=True)
    until = models.DateTimeField()
    reason = models.TextField(max_length=2500)
    class Meta:
        ordering = ['-created_at']

class Poster(models.Model):
    image = models.ImageField(upload_to='posters/')
    alt_text = models.CharField(max_length=512, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']

class Applicant(models.Model):
    ip = models.GenericIPAddressField()
    email = models.EmailField(max_length=256)
    mediums = models.TextField(max_length=2500)
    duration = models.TextField(max_length=2500)
    join_reason = models.TextField(max_length=2500)
    origin = models.TextField(max_length=1000)
    questions = models.TextField(max_length=2500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

# TODO: actually implemented moderator functionality
#
# this would require removing the IsAdminUser permission
# and checking if a user has a moderator instance associated
# with it inside the function
# there's probably a easier way than that but im too lazy
#
# class Moderator(models.Model):
    # user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
