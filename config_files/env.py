"""
环境变量加载工具
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# 加载.env文件（每次模块导入时重新加载）
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / '.env'
load_dotenv(env_path, override=True)


def get_env(key: str, default=None):
    """获取环境变量"""
    return os.getenv(key, default)


def get_bool(key: str, default=False):
    """获取布尔类型环境变量"""
    value = os.getenv(key, str(default))
    return value.lower() in ('true', '1', 'yes')


def get_int(key: str, default=0):
    """获取整数类型环境变量"""
    return int(os.getenv(key, str(default)))


def get_float(key: str, default=0.0):
    """获取浮点数类型环境变量"""
    return float(os.getenv(key, str(default)))


def get_list(key: str, default=None, sep=','):
    """获取列表类型环境变量"""
    value = os.getenv(key, '')
    if not value:
        return default or []
    return [item.strip() for item in value.split(sep)]


# ============================================
# 常用配置快捷访问
# ============================================

# LLM配置
LLM_PROVIDER = get_env('LLM_PROVIDER', 'mimo')
LLM_API_KEY = get_env('LLM_API_KEY', '')
LLM_BASE_URL = get_env('LLM_BASE_URL', 'https://token-plan-sgp.xiaomimimo.com/v1')
LLM_MODEL = get_env('LLM_MODEL', 'mimo-v2.5-pro')
LLM_TEMPERATURE = get_float('LLM_TEMPERATURE', 0.7)
LLM_MAX_TOKENS = get_int('LLM_MAX_TOKENS', 4096)

# Embedding配置
EMBEDDING_TYPE = get_env('EMBEDDING_TYPE', 'api')
EMBEDDING_MODEL = get_env('EMBEDDING_MODEL', 'deepseek-embedding')
EMBEDDING_API_KEY = get_env('EMBEDDING_API_KEY', LLM_API_KEY)
EMBEDDING_BASE_URL = get_env('EMBEDDING_BASE_URL', LLM_BASE_URL)

# ChromaDB配置
CHROMA_PERSIST_DIR = str(BASE_DIR / get_env('CHROMA_PERSIST_DIR', 'data/chroma_db'))
CHROMA_COLLECTION_NAME = get_env('CHROMA_COLLECTION_NAME', 'programming_docs')

# 搜索引擎配置
SEARCH_ENGINE = get_env('SEARCH_ENGINE', 'whoosh')
WHOOSH_INDEX_DIR = str(BASE_DIR / get_env('WHOOSH_INDEX_DIR', 'whoosh_index'))
ELASTICSEARCH_URL = get_env('ELASTICSEARCH_URL', 'http://localhost:9200')

# RAG配置
RAG_TOP_K = get_int('RAG_TOP_K', 5)
RAG_SIMILARITY_THRESHOLD = get_float('RAG_SIMILARITY_THRESHOLD', 0.3)
RAG_CHUNK_SIZE = get_int('RAG_CHUNK_SIZE', 500)
RAG_CHUNK_OVERLAP = get_int('RAG_CHUNK_OVERLAP', 50)

# 爬虫配置
CRAWLER_USER_AGENT = get_env('CRAWLER_USER_AGENT', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
CRAWLER_REQUEST_DELAY = get_int('CRAWLER_REQUEST_DELAY', 2)
CRAWLER_MAX_PAGES = get_int('CRAWLER_MAX_PAGES', 100)