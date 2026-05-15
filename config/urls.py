"""
URL configuration for AI Clawer project.
"""
from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', login_required(TemplateView.as_view(template_name='index.html')), name='home'),
    path('chat/', include('chat.urls')),
    path('knowledge/', include('knowledge.urls')),
    path('crawler/', include('crawler.urls')),
    path('accounts/', include('accounts.urls')),
]
