from django.contrib import admin

from .models import BlockchainRecord, Verification

admin.site.register(Verification)
admin.site.register(BlockchainRecord)
