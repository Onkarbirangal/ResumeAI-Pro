from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from apps.accounts.forms import UserRegistrationForm, UserLoginForm, UserProfileUpdateForm
from apps.accounts.models import UserProfile, NotificationPreference
from apps.subscriptions.models import SubscriptionPlan, UserSubscription
from apps.templates_manager.models import ResumeTemplate
from apps.resumes.models import Resume, PersonalInformation
from apps.admin_management.models import AuditLog
from apps.core.utils import get_client_ip

def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:index')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            full_name = form.cleaned_data['full_name'].strip()
            
            # Split full name into first and last name
            name_parts = full_name.split(' ', 1)
            first_name = name_parts[0]
            last_name = name_parts[1] if len(name_parts) > 1 else ''

            user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name
            )

            # Assign Free Plan
            free_plan = SubscriptionPlan.objects.filter(slug='free').first()
            if free_plan:
                UserSubscription.objects.update_or_create(
                    user=user,
                    defaults={
                        'plan': free_plan,
                        'billing_cycle': 'lifetime',
                        'status': 'active',
                        'ai_credits_balance': 10,
                    }
                )

            # Log registration
            AuditLog.objects.create(
                action='USER_REGISTRATION',
                category='auth',
                user_email=email,
                ip_address=get_client_ip(request),
                details={'full_name': full_name}
            )

            # Log user in
            login(request, user)
            messages.success(request, f"Welcome to ResumeAI Pro, {first_name}! Let's set up your profile.")
            return redirect('accounts:onboarding')
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:index')

    next_url = request.GET.get('next', 'dashboard:index')

    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            login_input = form.cleaned_data['email'].strip()
            password = form.cleaned_data['password']
            remember_me = form.cleaned_data.get('remember_me')

            # Look up user by email or username
            user_obj = User.objects.filter(email__iexact=login_input).first() or \
                       User.objects.filter(username__iexact=login_input).first()

            if user_obj:
                user = authenticate(request, username=user_obj.username, password=password)
                if user is not None:
                    # Check if user is suspended
                    if hasattr(user, 'profile') and user.profile.is_suspended:
                        messages.error(request, "Your account has been suspended. Please contact customer support.")
                        return render(request, 'accounts/login.html', {'form': form})

                    login(request, user)
                    
                    if not remember_me:
                        request.session.set_expiry(0)  # Browser close session
                    else:
                        request.session.set_expiry(1209600)  # 2 weeks

                    AuditLog.objects.create(
                        action='USER_LOGIN',
                        category='auth',
                        user_email=user.email,
                        ip_address=get_client_ip(request),
                    )

                    messages.success(request, f"Welcome back, {user.first_name or user.username}!")
                    if not user.profile.onboarding_completed:
                        return redirect('accounts:onboarding')
                    return redirect(next_url)
                else:
                    messages.error(request, "Invalid password. Please check your credentials.")
            else:
                messages.error(request, "No account found with this email or username.")
    else:
        form = UserLoginForm()

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})

def logout_view(request):
    if request.user.is_authenticated:
        AuditLog.objects.create(
            action='USER_LOGOUT',
            category='auth',
            user_email=request.user.email,
            ip_address=get_client_ip(request),
        )
        logout(request)
        messages.info(request, "You have been securely signed out. See you soon!")
    return redirect('core:home')

@login_required
def onboarding_view(request):
    profile = request.user.profile
    templates = ResumeTemplate.objects.filter(is_active=True).order_by('display_order')[:12]

    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'skip':
            profile.onboarding_completed = True
            profile.save()
            messages.info(request, "You can update your career preferences anytime from your profile.")
            return redirect('dashboard:index')

        # Collect onboarding form answers
        career_level = request.POST.get('career_level', 'fresher')
        target_role = request.POST.get('target_role', 'software_eng')
        goal = request.POST.get('goal', 'create_first')
        template_code = request.POST.get('template_code', 'modern_professional')

        profile.career_level = career_level
        profile.target_role = target_role
        profile.onboarding_completed = True
        profile.save()

        # Create initial personalized resume
        selected_template = ResumeTemplate.objects.filter(code=template_code).first() or \
                            ResumeTemplate.objects.filter(popular=True).first()

        role_display = dict(request.user.profile._meta.get_field('target_role').choices).get(target_role, 'Professional')
        new_resume = Resume.objects.create(
            user=request.user,
            title=f"{role_display} Resume",
            template=selected_template,
            target_job_role=role_display,
            primary_color=selected_template.default_primary_color if selected_template else '#4F46E5',
            accent_color=selected_template.default_secondary_color if selected_template else '#7C3AED',
        )

        # Pre-fill Personal Information
        PersonalInformation.objects.create(
            resume=new_resume,
            full_name=f"{request.user.first_name} {request.user.last_name}".strip(),
            email=request.user.email,
            phone=profile.phone,
            location=profile.location,
            professional_title=role_display,
        )
        new_resume.calculate_completion()

        messages.success(request, "Your personalized profile and first resume have been initialized!")
        return redirect('resumes:edit', resume_id=new_resume.id)

    return render(request, 'accounts/onboarding.html', {
        'profile': profile,
        'templates': templates,
    })

@login_required
def profile_view(request):
    profile = request.user.profile
    pref, _ = NotificationPreference.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_profile':
            form = UserProfileUpdateForm(request.POST, request.FILES, instance=profile)
            if form.is_valid():
                form.save()
                # Update User first/last name
                request.user.first_name = form.cleaned_data.get('first_name', request.user.first_name)
                request.user.last_name = form.cleaned_data.get('last_name', request.user.last_name)
                request.user.save()
                messages.success(request, "Profile updated successfully.")
                return redirect('accounts:profile')
        
        elif action == 'change_password':
            pwd_form = PasswordChangeForm(request.user, request.POST)
            if pwd_form.is_valid():
                user = pwd_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect('accounts:profile')
            else:
                for error in pwd_form.errors.values():
                    messages.error(request, error)

        elif action == 'update_notifications':
            pref.email_notifications = 'email_notifications' in request.POST
            pref.marketing_emails = 'marketing_emails' in request.POST
            pref.security_alerts = 'security_alerts' in request.POST
            pref.resume_download_alerts = 'resume_download_alerts' in request.POST
            pref.save()
            messages.success(request, "Notification preferences updated.")
            return redirect('accounts:profile')

    else:
        form = UserProfileUpdateForm(instance=profile, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })
        pwd_form = PasswordChangeForm(request.user)

    return render(request, 'accounts/profile.html', {
        'form': form,
        'pwd_form': pwd_form,
        'pref': pref,
        'profile': profile,
    })

def password_reset_request_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        if user:
            AuditLog.objects.create(
                action='PASSWORD_RESET_REQUESTED',
                category='security',
                user_email=email,
                ip_address=get_client_ip(request),
            )
        messages.success(request, "If an account with that email exists, password reset instructions have been dispatched.")
        return redirect('accounts:login')
    return render(request, 'accounts/password_reset.html')

@login_required
def delete_account_view(request):
    if request.method == 'POST':
        confirm_password = request.POST.get('confirm_password')
        if request.user.check_password(confirm_password):
            user = request.user
            AuditLog.objects.create(
                action='USER_ACCOUNT_DELETED',
                category='security',
                user_email=user.email,
                ip_address=get_client_ip(request),
            )
            logout(request)
            user.delete()
            messages.info(request, "Your account and all associated resumes have been permanently deleted.")
            return redirect('core:home')
        else:
            messages.error(request, "Incorrect password. Account deletion aborted.")
    return redirect('accounts:profile')
