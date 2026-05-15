"""Chat App URL配置"""
from django.urls import path
from . import views

app_name = 'chat'

urlpatterns = [
    # 页面
    path('', views.chat_page, name='chat_page'),
    # API
    path('api/send/', views.send_message, name='send_message'),
    path('api/history/', views.get_history, name='get_history'),
    path('api/clear/', views.clear_history, name='clear_history'),
]