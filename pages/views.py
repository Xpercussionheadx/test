from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
from django.urls import reverse_lazy
from django.views import generic
from django.contrib.auth.decorators import login_required  # <--- FIX 1
from django.db import transaction
from django.contrib import messages
from django.contrib.auth.models import User
from .models import UserPost, Profile, Transaction, Country, NationalPost, Notification
from django.db.models import Count

# Signup Logic
class CleanSignUpForm(UserCreationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields:
            self.fields[field].help_text = None

class SignUpView(generic.CreateView):
    form_class = CleanSignUpForm
    success_url = reverse_lazy('login')
    template_name = 'registration/signup.html'

# Homepage Wall Logic
def home_page_view(request):
    if request.method == "POST" and request.user.is_authenticated:
        content = request.POST.get('message')
        parent_id = request.POST.get('parent_id') # This might be None

        parent_obj = None
        if parent_id:
            parent_obj = UserPost.objects.filter(id=parent_id).first()
            # NEW: Create a notification for the author of the original post
            if parent_obj and parent_obj.author != request.user:
                Notification.objects.create(
                    user=parent_obj.author,
                    message=f"@{request.user.username} replied to your post!",
                    link='/' # Link to home wall
                )
        if content:
            UserPost.objects.create(author=request.user, content=content, parent=parent_obj)
        return redirect('home')

    # Ensure this line only gets top-level posts
    posts = UserPost.objects.filter(parent=None).order_by('-created_at')
    richest_users = Profile.objects.all().order_by('-balance')[:5]

    return render(request, 'home.html', {
        'posts': posts,
        'richest_users': richest_users
    })


# Profile Logic
def profile_view(request, username):
    profile_user = get_object_or_404(User, username=username)
    user_posts = UserPost.objects.filter(author=profile_user).order_by('-created_at')
    return render(request, 'profile.html', {
        'profile_user': profile_user,
        'user_posts': user_posts
    })

# Edit Bio Logic
@login_required
def edit_bio_view(request):
    if request.method == 'POST':
        new_bio = request.POST.get('bio')
        profile = request.user.profile
        profile.bio = new_bio
        profile.save()
        return redirect('profile', username=request.user.username)
    return render(request, 'edit_bio.html')

# MONEY LOGIC
@login_required
def send_money_view(request, username):
    receiver = get_object_or_404(User, username=username)

    if request.method == 'POST':
        try:
            # We use int() since we used IntegerField in models.py
            amount = int(request.POST.get('amount', 0))
        except ValueError:
            amount = 0

        if amount <= 0:
            messages.error(request, "You must send at least $1.")
        elif request.user.profile.balance < amount:
            messages.error(request, "Insufficient funds!")
        elif request.user == receiver:
            messages.error(request, "You can't pay yourself!")
        else:
            with transaction.atomic():
                request.user.profile.balance -= amount
                request.user.profile.save()

                receiver.profile.balance += amount
                receiver.profile.save()

                Transaction.objects.create(sender=request.user, receiver=receiver, amount=amount)

            messages.success(request, f"Sent ${amount} to {receiver.username}!")
            return redirect('profile', username=receiver.username)

    return render(request, 'send_money.html', {'receiver': receiver})

@login_required
def create_country_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        desc = request.POST.get('description')
        cost = 50 # The price to start a country

        if request.user.profile.balance < cost:
            messages.error(request, f"You need ${cost} to start a country!")
        elif Country.objects.filter(name__iexact=name).exists():
            messages.error(request, "A country with that name already exists!")
        else:
            with transaction.atomic():
                # Take the money
                request.user.profile.balance -= cost
                request.user.profile.save()

                # Create the country
                new_country = Country.objects.create(
                    name=name,
                    description=desc,
                    owner=request.user
                )
                # Automatically add the owner as a member
                new_country.members.add(request.user)

            messages.success(request, f"{name} has been founded!")
            return redirect('home')

    return render(request, 'create_country.html')

def country_list_view(request):
    # 1. Count the members for each country (population)
    # 2. Sort by 'priority' (ascending: 1, 2, 3...)
    # 3. Then sort by 'population' (descending: most members first)
    countries = Country.objects.annotate(
        population=Count('members')
    ).order_by('priority', '-population')

    return render(request, 'country_list.html', {'countries': countries})

@login_required
def join_country_view(request, country_id):
    # Find the specific country or show 404
    country = get_object_or_404(Country, id=country_id)
    # Add the logged-in user to the members list
    country.members.add(request.user)
    messages.success(request, f"Welcome to {country.name}! You are now a citizen.")
    return redirect('country_list')
@login_required
def country_detail_view(request, country_id):
    country = get_object_or_404(Country, id=country_id)
    members = country.members.all()

    if request.method == 'POST':
        # 1. Logic for donating to the Treasury
        if 'donate' in request.POST:
            try:
                amount = int(request.POST.get('amount', 0))
            except ValueError:
                amount = 0

            if amount > 0 and request.user.profile.balance >= amount:
                with transaction.atomic():
                    request.user.profile.balance -= amount
                    request.user.profile.save()
                    country.balance += amount
                    country.save()
                messages.success(request, f"You donated ${amount} to {country.name}!")
                return redirect('country_detail', country_id=country.id)
            else:
                messages.error(request, "Invalid amount or insufficient funds.")

        # 2. Handle Unlocking the Wall ($2000)
        elif 'unlock_wall' in request.POST:
            if request.user == country.owner and country.balance >= 2000:
                country.balance -= 2000
                country.has_national_wall = True
                country.save()
                messages.success(request, "National Wall Unlocked!")
                return redirect('country_detail', country_id=country.id)
            else:
                messages.error(request, "Insufficient Treasury funds or not the Leader.")

        # 3. Handle Posting to the National Wall (Replies included)
        elif 'post_msg' in request.POST:
            if request.user in members and country.has_national_wall:
                content = request.POST.get('content')
                parent_id = request.POST.get('parent_id')

                parent_obj = None
                if parent_id:
                    parent_obj = NationalPost.objects.filter(id=parent_id).first()

                if content:
                    NationalPost.objects.create(
                        country=country,
                        author=request.user,
                        content=content,
                        parent=parent_obj
                    )
                return redirect('country_detail', country_id=country.id)

    # Only show Top-Level posts (posts with no parent)
    national_posts = country.posts.filter(parent=None).order_by('-timestamp')

    return render(request, 'country_detail.html', {
        'country': country,
        'members': members,
        'national_posts': national_posts
    })


@login_required
def buy_flag_view(request, country_id):
    country = get_object_or_404(Country, id=country_id, owner=request.user)
    cost = 250

    if request.method == 'POST':
        new_flag = request.POST.get('flag_emoji')
        if country.balance >= cost:
            country.balance -= cost
            country.flag = new_flag
            country.save()
            messages.success(request, f"National flag updated to {new_flag}!")
        else:
            messages.error(request, "The Treasury doesn't have enough money!")

    return redirect('country_detail', country_id=country.id)


@login_required
def inbox_view(request):
    # Get the user's notifications
    notes = request.user.notifications.all().order_by('-timestamp')
    # Mark them as read when the user looks at them
    notes.update(is_read=True)
    return render(request, 'inbox.html', {'notes': notes})
