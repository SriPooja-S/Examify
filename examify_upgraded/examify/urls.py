from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required


def smart_redirect(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    if request.user.role == 'faculty' or request.user.role == 'admin':
        return redirect('faculty:dashboard')
    return redirect('student:dashboard')


urlpatterns = [
    path('admin/',     admin.site.urls),
    path('accounts/',  include('apps.accounts.urls',       namespace='accounts')),
    path('faculty/',   include('apps.exams.faculty_urls',  namespace='faculty')),
    path('student/',   include('apps.exams.student_urls',  namespace='student')),
    path('dashboard/', smart_redirect, name='dashboard'),
    path('',           lambda r: redirect('accounts:login'), name='home'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
