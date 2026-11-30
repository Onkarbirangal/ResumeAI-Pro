import json
from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_protect
from apps.ai_assistant.ai_service import call_ai_service
from apps.ai_assistant.models import AIUsageHistory

@login_required
def ai_assistant_view(request):
    usage_records = AIUsageHistory.objects.filter(user=request.user).order_by('-created_at')[:10]
    sub = getattr(request.user, 'subscription', None)
    credits_left = sub.ai_credits_balance if sub else 10

    return render(request, 'ai_assistant/index.html', {
        'usage_records': usage_records,
        'credits_left': credits_left,
    })

@csrf_protect
@login_required
def ai_generate_api(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST required'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        feature_type = data.get('feature_type', 'summary_generation')
        role = data.get('role', 'Software Engineer')
        skills = data.get('skills', '')

        if feature_type == 'objective_generation':
            prompt = f"Write a focused, concise career objective statement for a {role} candidate with skills: {skills}."
        elif feature_type == 'skills_suggestion':
            prompt = f"Suggest the top 12 high-impact ATS technical & soft skills for a {role}."
        elif feature_type == 'project_description':
            prompt = f"Write a compelling, results-focused technical project description for '{role}' using technologies: {skills}."
        else:
            prompt = f"Generate a compelling, high-impact professional summary for a {role}. Key skills: {skills}."

        generated_text = call_ai_service(request.user, prompt, feature_type=feature_type)

        return JsonResponse({
            'status': 'success',
            'content': generated_text,
            'credits_left': getattr(request.user.subscription, 'ai_credits_balance', 0) if hasattr(request.user, 'subscription') else 10
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

@csrf_protect
@login_required
def ai_improve_api(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST required'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        content = data.get('content', '').strip()
        tone = data.get('tone', 'professional')
        action_type = data.get('action_type', 'bullet_points')

        if not content:
            return JsonResponse({'status': 'error', 'message': 'No content provided'}, status=400)

        prompt = f"Rewrite and improve the following resume text to make it quantifiable, impactful, and in a {tone} tone:\n\n{content}"
        improved_text = call_ai_service(request.user, prompt, feature_type=action_type)

        return JsonResponse({
            'status': 'success',
            'content': improved_text,
            'credits_left': getattr(request.user.subscription, 'ai_credits_balance', 0) if hasattr(request.user, 'subscription') else 10
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
