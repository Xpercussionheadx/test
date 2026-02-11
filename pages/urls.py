from django.contrib import admin
from django.urls import path, include
from pages import views
from pages.views import SignUpView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('accounts/signup/', SignUpView.as_view(), name='signup'),
    path('', views.home_page_view, name='home'),
    path('profile/<str:username>/', views.profile_view, name='profile'),
    path('edit-bio/', views.edit_bio_view, name='edit_bio'),
    path('send-money/<str:username>/', views.send_money_view, name='send_money'),
    path('create-country/', views.create_country_view, name='create_country'),
    path('countries/', views.country_list_view, name='country_list'),
    path('join-country/<int:country_id>/', views.join_country_view, name='join_country'),
    path('country/<int:country_id>/', views.country_detail_view, name='country_detail'),
    path('country/<int:country_id>/buy-flag/', views.buy_flag_view, name='buy_flag'),
    path('inbox/', views.inbox_view, name='inbox'), # <--- ADD THIS LINE
]
