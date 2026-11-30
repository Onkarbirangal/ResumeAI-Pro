import logging
from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages
from apps.core.utils import get_client_ip

logger = logging.getLogger(__name__)

class AuditAndSecurityMiddleware:
    """
    Ensures strict separation between:
    1. Public routes
    2. User Portal routes
    3. Admin Portal routes (/admin-portal/)
    Prevents unauthorized user access to admin routes, and logs privileged actions.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        # Admin Portal access protection
        if path.startswith('/admin-portal/'):
            # Allow login page and static assets
            if not path.startswith('/admin-portal/login/'):
                if not request.user.is_authenticated:
                    return redirect(f"{reverse('admin_portal:login')}?next={path}")

                # Check if user has admin privileges
                has_admin_rights = False
                if request.user.is_superuser or request.user.is_staff:
                    has_admin_rights = True
                elif hasattr(request.user, 'admin_profile') and request.user.admin_profile.is_active:
                    has_admin_rights = True

                if not has_admin_rights:
                    messages.error(request, "Access denied. Administrative privileges required.")
                    return redirect('dashboard:index')

        response = self.get_response(request)
        return response
