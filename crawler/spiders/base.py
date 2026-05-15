"""
爬虫基类 - 开放接口
继承此类并实现 crawl() 方法即可接入新数据源
"""
import time
import logging
import requests
from typing import List, Dict, Optional
from abc import ABC, abstractmethod

from bs4 import BeautifulSoup
from django.conf import settings

logger = logging.getLogger('crawler')


class BaseSpider(ABC):
    """
    爬虫基类

    使用方法：
        1. 继承此类
        2. 实现 crawl() 方法
        3. 在 crawler/spiders/__init__.py 的 get_spider() 中注册

    crawl() 返回格式：
        [
            {
                'title': '文章标题',
                'content': '文章内容（纯文本或HTML）',
                'url': 'https://...',
                'source_type': '数据源标识',
                'author': '作者',
                'category': '分类',
                'tags': '标签1,标签2',
            },
            ...
        ]
    """

    MAX_CONTENT_LENGTH = 50000  # 单条内容最大字符数

    def __init__(self, task_id: int = None):
        self.task_id = task_id
        self.config = settings.CRAWLER_CONFIG
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.config.get('user_agent', ''),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })
        self.delay = self.config.get('request_delay', 2)
        self.max_pages = self.config.get('max_pages', 100)
        self.crawled_count = 0
        self._stop_flag = False

    @abstractmethod
    def crawl(self, url: str = None, keywords: str = None, max_pages: int = None) -> List[Dict]:
        """
        执行爬取（子类必须实现）

        Args:
            url: 起始URL（可选）
            keywords: 搜索关键词（可选）
            max_pages: 最大爬取页数

        Returns:
            List[Dict]，每项包含 title, content, url, source_type, author, category, tags
        """
        raise NotImplementedError

    def stop(self):
        """停止爬取"""
        self._stop_flag = True

    def fetch_page(self, url: str, params: Dict = None, encoding: str = None) -> Optional[str]:
        """获取页面HTML"""
        if self._stop_flag:
            return None
        try:
            time.sleep(self.delay)
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            if encoding:
                response.encoding = encoding
            elif response.apparent_encoding:
                response.encoding = response.apparent_encoding
            return response.text
        except requests.RequestException as e:
            logger.error(f"请求失败: {url}, 错误: {e}")
            return None

    def parse_html(self, html: str) -> BeautifulSoup:
        """解析HTML"""
        return BeautifulSoup(html, 'lxml')

    def clean_text(self, text: str) -> str:
        """清理文本"""
        import re
        if not text:
            return ''
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def truncate_content(self, content: str) -> str:
        """截断超长内容"""
        if len(content) > self.MAX_CONTENT_LENGTH:
            return content[:self.MAX_CONTENT_LENGTH] + '...(内容已截断)'
        return content

    def update_task_status(self, status: str, pages_crawled: int = None, items_saved: int = None, error: str = None):
        """更新任务状态"""
        if not self.task_id:
            return
        try:
            from crawler.models import CrawlerTask
            task = CrawlerTask.objects.get(id=self.task_id)
            task.status = status
            if pages_crawled is not None:
                task.pages_crawled = pages_crawled
            if items_saved is not None:
                task.items_saved = items_saved
            if error:
                task.error_message = error
            task.save()
        except Exception as e:
            logger.error(f"更新任务状态失败: {e}")