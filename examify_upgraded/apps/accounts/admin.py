from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import UserProfile

@admin.register(UserProfile)
class UserProfileAdmin(BaseUserAdmin):
    list_display  = ('username', 'get_full_name', 'email', 'role', 'is_active', 'date_joined')
    list_filter   = ('role', 'is_active', 'is_staff')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    list_editable = ('role',)

    fieldsets = BaseUserAdmin.fieldsets + (
        ('Examify Profile', {
            'fields': ('role', 'phone', 'profile_pic', 'ai_validation_enabled')
        }),
    )

    def get_full_name(self, obj):
        return obj.get_full_name() or '—'
    get_full_name.short_description = 'Name'

# Admin Site Customization (Sets the titles at the top)
admin.site.site_header  = 'Examify Administration'
admin.site.site_title   = 'Examify Admin'
admin.site.index_title  = 'Examify Control Panel'