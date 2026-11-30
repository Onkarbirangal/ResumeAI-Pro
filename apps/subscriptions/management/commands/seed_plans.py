from django.core.management.base import BaseCommand
from apps.subscriptions.models import SubscriptionPlan, Coupon

class Command(BaseCommand):
    help = "Seeds standard subscription plans and demo coupons."

    def handle(self, *args, **options):
        plans_data = [
            {
                'name': 'Free Forever',
                'slug': 'free',
                'plan_type': 'free',
                'description': 'Ideal for beginners and students building their first professional resume.',
                'price_monthly': 0.00,
                'price_yearly': 0.00,
                'max_resumes': 2,
                'max_ai_credits_monthly': 10,
                'max_ats_checks': 3,
                'allow_docx_export': False,
                'allow_all_templates': False,
                'priority_support': False,
                'features_list': [
                    '2 Active Resumes',
                    '20+ Core Free Templates',
                    '10 Monthly AI Credits',
                    '3 ATS Resume Checks',
                    'High-Resolution PDF Export',
                    'Community Support',
                ],
                'display_order': 1,
            },
            {
                'name': 'Pro Professional',
                'slug': 'pro',
                'plan_type': 'pro',
                'description': 'For active job seekers who want maximum interview callbacks with AI optimization.',
                'price_monthly': 9.99,
                'price_yearly': 79.99,
                'max_resumes': 15,
                'max_ai_credits_monthly': 150,
                'max_ats_checks': 50,
                'allow_docx_export': True,
                'allow_all_templates': True,
                'priority_support': False,
                'features_list': [
                    '15 Active Resumes',
                    'All 60+ Premium Templates Unlocked',
                    '150 Monthly AI Credits',
                    'Unlimited ATS Resume Analyses',
                    'AI Job Description Matcher',
                    'AI Cover Letter Generator',
                    'PDF & Editable Word (DOCX) Export',
                    'Version History & Comparison',
                    'Standard Email Support',
                ],
                'display_order': 2,
            },
            {
                'name': 'Premium Enterprise',
                'slug': 'premium',
                'plan_type': 'premium',
                'description': 'Unlimited power for senior leaders, career switchers, and executives.',
                'price_monthly': 19.99,
                'price_yearly': 149.99,
                'max_resumes': -1,
                'max_ai_credits_monthly': -1,
                'max_ats_checks': -1,
                'allow_docx_export': True,
                'allow_all_templates': True,
                'priority_support': True,
                'features_list': [
                    'Unlimited Resumes & Versions',
                    'All 60+ Premium Templates & Custom Colors',
                    'Unlimited AI Generation & Rewrites',
                    'Unlimited ATS Scoring & Deep Audits',
                    'Unlimited AI Cover Letters',
                    'Instant PDF & DOCX Export',
                    'Priority 24/7 Human & AI Support',
                    'Custom Personal Branding Link',
                ],
                'display_order': 3,
            },
        ]

        for p in plans_data:
            plan, created = SubscriptionPlan.objects.update_or_create(
                slug=p['slug'],
                defaults=p
            )
            status = "Created" if created else "Updated"
            self.stdout.write(f"  {status} plan: {plan.name}")

        # Seed coupon
        coupon, created = Coupon.objects.update_or_create(
            code='LAUNCH50',
            defaults={
                'discount_percentage': 50,
                'max_uses': 500,
                'is_active': True,
            }
        )
        self.stdout.write(f"  {'Created' if created else 'Updated'} coupon: {coupon.code} (50% OFF)")
        self.stdout.write(self.style.SUCCESS("Successfully seeded subscription plans and coupons!"))
