import uuid
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.support.models import Feedback, ContactMessage, SupportTicket
from apps.cms.models import FAQ

def support_home_view(request):
    faqs = FAQ.objects.filter(is_published=True).order_by('display_order')
    return render(request, 'user/support.html', {'faqs': faqs})

def contact_submit_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()
        if name and email and message:
            ContactMessage.objects.create(name=name, email=email, subject=subject, message=message)
            messages.success(request, "Your message has been sent. Our team will get back to you shortly.")
    return redirect('support:home')

def feedback_submit_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '')
        email = request.POST.get('email', '')
        rating = int(request.POST.get('rating', 5))
        category = request.POST.get('category', 'Platform Experience')
        message = request.POST.get('message', '').strip()

        Feedback.objects.create(
            user=request.user if request.user.is_authenticated else None,
            name=name,
            email=email,
            rating=rating,
            category=category,
            message=message
        )
        messages.success(request, "Thank you for your valuable feedback!")
    return redirect('support:home')

@login_required
def tickets_list_view(request):
    tickets = SupportTicket.objects.filter(user=request.user).order_by('-updated_at')
    return render(request, 'user/tickets.html', {'tickets': tickets})

@login_required
def create_ticket_view(request):
    if request.method == 'POST':
        subject = request.POST.get('subject', '').strip()
        priority = request.POST.get('priority', 'medium')
        message = request.POST.get('message', '').strip()

        if subject and message:
            t_id = f"TCK-{uuid.uuid4().hex[:6].upper()}"
            ticket = SupportTicket.objects.create(
                user=request.user,
                ticket_id=t_id,
                subject=subject,
                priority=priority,
                status='open',
                message=message
            )
            messages.success(request, f"Support ticket #{t_id} submitted. Our team will review it promptly.")
            return redirect('support:tickets')

    return render(request, 'user/create_ticket.html')

@login_required
def ticket_detail_view(request, ticket_id):
    ticket = get_object_or_404(SupportTicket, ticket_id=ticket_id, user=request.user)
    return render(request, 'user/ticket_detail.html', {'ticket': ticket})
