# Crawlers spiders module
# 爬虫插件入口 - 各数据源爬虫在此注册

from crawler.spiders.base import BaseSpider

__all__ = ['BaseSpider', 'get_spider', 'get_available_spiders']


def get_available_spiders():
    """返回所有可用的爬虫数据源（需实现后注册）"""
    return [
        {
            'id': 'custom',
            'name': '自定义爬虫',
            'description': '请继承 BaseSpider 实现 crawl() 方法后注册',
            'language': 'zh',
            'status': 'active',
        },
    ]


def get_spider(source_type: str, task_id: int = None):
    """
    工厂方法：根据数据源类型获取爬虫实例

    使用方法：
        1. 继承 BaseSpider，实现 crawl() 方法
        2. 在此函数中注册映射
        3. 爬虫返回 List[Dict]，每项包含 title/content/url/source_type/author/category/tags

    示例：
        from crawler.spiders.runoob import RunoobSpider
        if source_type == 'runoob':
            return RunoobSpider(task_id=task_id)
    """
    # === 在下方注册你的爬虫 ===
    # if source_type == 'runoob':
    #     from crawler.spiders.runoob import RunoobSpider
    #     return RunoobSpider(task_id=task_id)

    return None