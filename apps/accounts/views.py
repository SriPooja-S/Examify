from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils.http import url_has_allowed_host_and_scheme
from apps.accounts.models import UserProfile


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        identifier = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        remember = request.POST.get('remember') == 'on'

        # Support login by either username or email
        user = authenticate(request, username=identifier, password=password)
        if user is None and '@' in identifier:
            matched = UserProfile.objects.filter(email__iexact=identifier).first()
            if matched:
                user = authenticate(request, username=matched.username, password=password)

        if user is not None:
            login(request, user)
            if remember:
                request.session.set_expiry(60 * 60 * 24 * 14)  # 14 days
            else:
                request.session.set_expiry(0)  # Expire on browser close

            next_url = request.POST.get('next') or request.GET.get('next') or ''
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect('dashboard')

        messages.error(request, 'Invalid username/email or password. Please try again.')

    return render(request, 'accounts/login.html')


def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out.')
    return redirect('accounts:login')


def register_view(request):
    messages.info(
        request,
        'Institutional accounts are provisioned by your administrator. Please contact your department admin or use a demo account.'
    )
    return redirect('accounts:login')


@login_required
def settings_view(request):
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', user.first_name).strip()
        user.last_name  = request.POST.get('last_name',  user.last_name).strip()
        user.phone      = request.POST.get('phone',      user.phone).strip()
        user.save(update_fields=['first_name', 'last_name', 'phone'])
        messages.success(request, 'Settings saved.')
        return redirect('accounts:settings')
    return render(request, 'accounts/settings.html', {'user': request.user})
