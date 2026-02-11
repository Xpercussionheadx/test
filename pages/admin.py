from django.contrib import admin
from .models import UserPost, Profile, Transaction, Country

@admin.register(UserPost)
class UserPostAdmin(admin.ModelAdmin):
    list_display = ('author', 'content', 'created_at')

@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    # This adds the columns you want to see in the list
    list_display = ('name', 'priority', 'balance', 'owner')
    # This makes the priority box clickable and editable from the list!
    list_editable = ('priority',)

# Register the remaining models normally
admin.site.register(Profile)
admin.site.register(Transaction)
