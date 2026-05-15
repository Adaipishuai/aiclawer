"""
Django settings for AI Clawer - 编程问答小助手
"""

import os
import sys
from pathlib import Path

from config_files.env import (
    get_env, get_bool, get_int, get_float,
    CHROMA_PERSIST_DIR, CHROMA_COLLECTION_NAME,
    WHOOSH_INDEX_DIR, SEARCH_ENGINE,
    RAG_TOP_K, RAG_SIMILARITY_THRESHOLD, RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP,
    CRAWLER_USER_AGENT, CRAWLER_REQUEST_DELAY, CRAWLER_MAX_PAGES,
)

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# 将项目根目录加入sys.path
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = get_env('DJANGO_SECRET_KEY', 'django-insecure-441_+r#$v8z3gtd2l@mndu*@=f5wb8=1q!1ku^0q1)*9__i+s$')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = get_bool('DJANGO_DEBUG', True)

ALLOWED_HOSTS = get_env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # 第三方
    'rest_framework',
    'corsheaders',
    # 项目App
    'chat',
    'knowledge',
    'crawler',
    'accounts',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# CORS配置
CORS_ALLOW_ALL_ORIGINS = DEBUG

# 登录URL配置
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/accounts/login/'

# ============================================
# REST Framework配置
# ============================================
REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'EXCEPTION_HANDLER': 'rest_framework.views.exception_handler',
}

# ============================================
# 大模型配置（每次访问动态读取.env）
# ============================================
LLM_CONFIG = {
    'provider': property(lambda self: get_env('LLM_PROVIDER', 'mimo')),
    'api_key': property(lambda self: get_env('LLM_API_KEY', '')),
    'base_url': property(lambda self: get_env('LLM_BASE_URL', 'https://token-plan-sgp.xiaomimimo.com/v1')),
    'model': property(lambda self: get_env('LLM_MODEL', 'mimo-v2.5-pro')),
    'temperature': property(lambda self: get_float('LLM_TEMPERATURE', 0.7)),
    'max_tokens': property(lambda self: get_int('LLM_MAX_TOKENS', 1048576)),
}

class _LLMConfigProxy:
    def __getitem__(self, key):
        if key == 'provider': return get_env('LLM_PROVIDER', 'mimo')
        if key == 'api_key': return get_env('LLM_API_KEY', '')
        if key == 'base_url': return get_env('LLM_BASE_URL', 'https://token-plan-sgp.xiaomimimo.com/v1')
        if key == 'model': return get_env('LLM_MODEL', 'mimo-v2.5-pro')
        if key == 'temperature': return get_float('LLM_TEMPERATURE', 0.7)
        if key == 'max_tokens': return get_int('LLM_MAX_TOKENS', 4096)
    def get(self, key, default=None):
        try: return self[key]
        except: return default

LLM_CONFIG = _LLMConfigProxy()

class _EmbeddingConfigProxy:
    def __getitem__(self, key):
        if key == 'type': return get_env('EMBEDDING_TYPE', 'api')
        if key == 'model': return get_env('EMBEDDING_MODEL', 'mimo-v2.5-pro')
        if key == 'api_key': return get_env('EMBEDDING_API_KEY', get_env('LLM_API_KEY', ''))
        if key == 'base_url': return get_env('EMBEDDING_BASE_URL', get_env('LLM_BASE_URL', 'https://token-plan-sgp.xiaomimimo.com/v1'))
    def get(self, key, default=None):
        try: return self[key]
        except: return default

EMBEDDING_CONFIG = _EmbeddingConfigProxy()

# ============================================
# ChromaDB配置
# ============================================
CHROMA_CONFIG = {
    'persist_dir': CHROMA_PERSIST_DIR,
    'collection_name': CHROMA_COLLECTION_NAME,
}

# ============================================
# 搜索引擎配置
# ============================================
SEARCH_CONFIG = {
    'engine': SEARCH_ENGINE,
    'whoosh_index_dir': WHOOSH_INDEX_DIR,
    'elasticsearch_url': get_env('ELASTICSEARCH_URL', 'http://localhost:9200'),
}

# ============================================
# RAG配置
# ============================================
RAG_CONFIG = {
    'top_k': RAG_TOP_K,
    'similarity_threshold': RAG_SIMILARITY_THRESHOLD,
    'chunk_size': RAG_CHUNK_SIZE,
    'chunk_overlap': RAG_CHUNK_OVERLAP,
}

# ============================================
# 爬虫配置
# ============================================
CRAWLER_CONFIG = {
    'user_agent': CRAWLER_USER_AGENT,
    'request_delay': CRAWLER_REQUEST_DELAY,
    'max_pages': CRAWLER_MAX_PAGES,
}

# ============================================
# 日志配置
# ============================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file': {
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'data' / 'django.log',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'chat': {
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'knowledge': {
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'crawler': {
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}