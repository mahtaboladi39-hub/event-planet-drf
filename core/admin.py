from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Attribute, Event, EventAttributeValue, EventResult, Feedback, Registration, Stage, User

admin.site.site_header = "پنل مدیریت ایونت پلنت"
admin.site.site_title = "مدیریت ایونت پلنت"
admin.site.index_title = "مدیریت رویدادها و کاربران"


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ["email"]
    list_display = ["email", "name", "role", "is_staff"]
    fieldsets = ((None, {"fields": ("email", "password")}), ("Profile", {"fields": ("name", "role", "is_organizer")}), ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}))
    add_fieldsets = ((None, {"classes": ["wide"], "fields": ("email", "name", "role", "is_organizer", "password1", "password2")} ),)
    search_fields = ["email", "name"]


admin.site.register([Event, Stage, Attribute, EventAttributeValue, Registration, Feedback, EventResult])
