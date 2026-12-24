from django.contrib import admin
from .models import Bulletin

@admin.register(Bulletin)
class BulletinAdmin(admin.ModelAdmin):
    list_display = ('election', 'liste')
    list_filter = ('election',)
