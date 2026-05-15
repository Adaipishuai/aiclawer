"""Crawler App 数据模型"""
import json
from django.db import models
from django.utils import timezone


class CrawlerTask(models.Model):
    """爬虫任务"""
    STATUS_CHOICES = [
        ('pending', '待执行'),
        ('running', '运行中'),
        ('completed', '已完成'),
        ('failed', '执行失败'),
        ('stopped', '已停止'),
    ]

    name = models.CharField('任务名称', max_length=200)
    source_type = models.CharField('数据源类型', max_length=50, choices=[
        ('csdn', 'CSDN'),
        ('juejin', '掘金'),
        ('cnblogs', '博客园'),
        ('zhihu', '知乎'),
        ('segmentfault', 'SegmentFault'),
        ('oschina', '开源中国'),
        ('stackoverflow', 'Stack Overflow'),
        ('github', 'GitHub'),
        ('mdn', 'MDN Web Docs'),
        ('runoob', '菜鸟教程'),
        ('w3school', 'W3School'),
        ('python_docs', 'Python官方文档'),
        ('custom', '自定义'),
    ])
    url = models.URLField('起始URL', blank=True, default='')
    keywords = models.CharField('搜索关键词', max_length=500, blank=True, default='')
    max_pages = models.IntegerField('最大爬取页数', default=50)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    pages_crawled = models.IntegerField('已爬取页数', default=0)
    items_saved = models.IntegerField('已保存条目数', default=0)
    error_message = models.TextField('错误信息', blank=True, default='')
    config = models.JSONField('任务配置', default=dict, blank=True)
    started_at = models.DateTimeField('开始时间', null=True, blank=True)
    finished_at = models.DateTimeField('完成时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '爬虫任务'
        verbose_name_plural = '爬虫任务'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.get_source_type_display()})"

    def get_progress(self):
        """获取进度百分比"""
        if self.max_pages <= 0:
            return 0
        return min(round(self.pages_crawled / self.max_pages * 100, 1), 100)


class CrawledItem(models.Model):
    """爬取的数据条目"""
    task = models.ForeignKey(
        CrawlerTask,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='所属任务'
    )
    title = models.CharField('标题', max_length=500)
    content = models.TextField('内容')
    url = models.URLField('来源URL', max_length=1000)
    source_type = models.CharField('来源类型', max_length=50)
    author = models.CharField('作者', max_length=200, blank=True, default='')
    category = models.CharField('分类', max_length=200, blank=True, default='')
    tags = models.CharField('标签', max_length=500, blank=True, default='')
    published_at = models.DateTimeField('发布时间', null=True, blank=True)
    is_imported = models.BooleanField('是否已导入知识库', default=False)
    document_id = models.IntegerField('关联文档ID', null=True, blank=True)
    metadata = models.JSONField('元数据', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '爬取条目'
        verbose_name_plural = '爬取条目'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['source_type']),
            models.Index(fields=['is_imported']),
        ]

    def __str__(self):
        return self.title