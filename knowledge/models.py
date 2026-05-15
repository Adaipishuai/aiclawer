"""Knowledge App 数据模型"""
import json
from django.db import models
from django.utils import timezone


class DataSource(models.Model):
    """数据源配置"""
    name = models.CharField('数据源名称', max_length=100, unique=True)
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
    url = models.URLField('基础URL', blank=True, default='')
    description = models.TextField('描述', blank=True, default='')
    is_active = models.BooleanField('是否启用', default=True)
    config = models.JSONField('配置参数', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '数据源'
        verbose_name_plural = '数据源'
        ordering = ['name']

    def __str__(self):
        return self.name


class Document(models.Model):
    """文档/知识条目"""
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '处理失败'),
    ]

    title = models.CharField('标题', max_length=500)
    content = models.TextField('内容')
    url = models.URLField('来源URL', blank=True, default='')
    source = models.ForeignKey(
        DataSource,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='documents',
        verbose_name='数据源'
    )
    source_type = models.CharField('来源类型', max_length=50, blank=True, default='manual')
    category = models.CharField('分类', max_length=100, blank=True, default='')
    tags = models.CharField('标签', max_length=500, blank=True, default='')
    status = models.CharField('处理状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    chunk_count = models.IntegerField('分块数量', default=0)
    metadata = models.JSONField('元数据', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '文档'
        verbose_name_plural = '文档'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['source_type']),
            models.Index(fields=['status']),
            models.Index(fields=['category']),
        ]

    def __str__(self):
        return self.title

    def get_tags_list(self):
        """获取标签列表"""
        if self.tags:
            return [t.strip() for t in self.tags.split(',') if t.strip()]
        return []

    def set_tags(self, tags_list):
        """设置标签列表"""
        self.tags = ','.join(tags_list)


class DocumentChunk(models.Model):
    """文档分块"""
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='chunks',
        verbose_name='所属文档'
    )
    chunk_index = models.IntegerField('分块序号', default=0)
    content = models.TextField('分块内容')
    token_count = models.IntegerField('Token数量', default=0)
    vector_id = models.CharField('向量ID', max_length=100, blank=True, default='')
    metadata = models.JSONField('元数据', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '文档分块'
        verbose_name_plural = '文档分块'
        ordering = ['document', 'chunk_index']
        indexes = [
            models.Index(fields=['document', 'chunk_index']),
            models.Index(fields=['vector_id']),
        ]

    def __str__(self):
        return f"{self.document.title} - Chunk {self.chunk_index}"


class SearchLog(models.Model):
    """搜索日志"""
    query = models.TextField('搜索查询')
    results_count = models.IntegerField('结果数量', default=0)
    source = models.CharField('搜索来源', max_length=50, default='chat')
    response_time = models.FloatField('响应时间(ms)', default=0)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '搜索日志'
        verbose_name_plural = '搜索日志'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.query[:50]} - {self.created_at}"