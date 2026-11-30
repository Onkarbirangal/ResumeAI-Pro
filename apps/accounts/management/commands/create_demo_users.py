from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from apps.accounts.models import UserProfile, AdminProfile
from apps.subscriptions.models import SubscriptionPlan, UserSubscription

class Command(BaseCommand):
    help = "Creates initial demo accounts: superadmin, admin, support, and a demo candidate user."

    def handle(self, *args, **options):
        free_plan = SubscriptionPlan.objects.filter(slug='free').first()
        pro_plan = SubscriptionPlan.objects.filter(slug='pro').first()

        # 1. Super Admin Account
        superadmin, created = User.objects.get_or_create(
            username='admin@resumeaipro.com',
            defaults={
                'email': 'admin@resumeaipro.com',
                'first_name': 'Alexander',
                'last_name': 'Stone',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        superadmin.set_password('Admin@123456')
        superadmin.save()
        
        AdminProfile.objects.update_or_create(
            user=superadmin,
            defaults={
                'role': 'super_admin',
                'department': 'Executive & Engineering',
                'is_active': True,
            }
        )
        self.stdout.write(f"  Super Admin user: admin@resumeaipro.com / Admin@123456")

        # 2. Staff Admin Account
        admin_user, created = User.objects.get_or_create(
            username='manager@resumeaipro.com',
            defaults={
                'email': 'manager@resumeaipro.com',
                'first_name': 'Sarah',
                'last_name': 'Jenkins',
                'is_staff': True,
                'is_superuser': False,
            }
        )
        admin_user.set_password('Admin@123456')
        admin_user.save()
        
        AdminProfile.objects.update_or_create(
            user=admin_user,
            defaults={
                'role': 'admin',
                'department': 'Operations',
                'is_active': True,
            }
        )
        self.stdout.write(f"  Admin user: manager@resumeaipro.com / Admin@123456")

        # 3. Regular Demo Candidate User
        candidate, created = User.objects.get_or_create(
            username='user@resumeaipro.com',
            defaults={
                'email': 'user@resumeaipro.com',
                'first_name': 'David',
                'last_name': 'Miller',
                'is_staff': False,
                'is_superuser': False,
            }
        )
        candidate.set_password('User@123456')
        candidate.save()

        # Update profile
        if hasattr(candidate, 'profile'):
            profile = candidate.profile
            profile.phone = '+1 (555) 234-5678'
            profile.location = 'San Francisco, CA'
            profile.career_level = 'experienced'
            profile.target_role = 'fullstack_dev'
            profile.onboarding_completed = True
            profile.save()

        # Attach subscription
        if pro_plan:
            UserSubscription.objects.update_or_create(
                user=candidate,
                defaults={
                    'plan': pro_plan,
                    'billing_cycle': 'monthly',
                    'status': 'active',
                    'ai_credits_balance': 150,
                }
            )

        self.stdout.write(f"  Demo User: user@resumeaipro.com / User@123456 (Pro Plan)")
        self.stdout.write(self.style.SUCCESS("\nSuccessfully created all demo users!"))
