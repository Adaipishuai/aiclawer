"""Crawler App URL配置"""
from django.urls import path
from . import views

app_name = 'crawler'

urlpatterns = [
    # 页面
    path('', views.crawler_page, name='crawler_page'),
    # API
    path('api/tasks/', views.CrawlerTaskListView, name='task_list'),
    path('api/tasks/create/', views.create_task, name='create_task'),
    path('api/tasks/<int:pk>/', views.CrawlerTaskDetailView, name='task_detail'),
    path('api/tasks/<int:pk>/run/', views.run_task, name='run_task'),
    path('api/tasks/<int:pk>/stop/', views.stop_task, name='stop_task'),
    path('api/tasks/<int:pk>/import/', views.import_to_knowledge, name='import_to_knowledge'),
    path('api/sources/', views.DataSourceListView.as_view(), name='source_list'),
]