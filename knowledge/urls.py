"""Knowledge App URL配置"""
from django.urls import path
from . import views

app_name = 'knowledge'

urlpatterns = [
    # 页面
    path('', views.knowledge_page, name='knowledge_page'),
    # API
    path('api/documents/', views.DocumentListCreateView, name='document_list'),
    path('api/documents/<int:pk>/', views.DocumentDetailView, name='document_detail'),
    path('api/upload/', views.upload_document, name='upload_document'),
    path('api/search/', views.search_knowledge, name='search_knowledge'),
    path('api/stats/', views.knowledge_stats, name='knowledge_stats'),
]