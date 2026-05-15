"""Crawler App 视图 - 数据采集管理"""
import logging
import threading

from django.shortcuts import render, redirect
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt

from crawler.models import CrawlerTask, CrawledItem
from crawler.spiders import get_spider, get_available_spiders
from knowledge.models import Document

logger = logging.getLogger('crawler')

_running_spiders = {}


def crawler_page(request):
    """爬虫管理页面 - 仅管理员可访问"""
    if not request.user.is_authenticated:
        return redirect('/accounts/login/?next=/crawler/')
    if not request.user.is_staff:
        return render(request, '403.html', status=403)
    return render(request, 'crawler/crawler.html')


@api_view(['GET'])
def CrawlerTaskListView(request):
    """爬虫任务列表"""
    tasks = CrawlerTask.objects.all().order_by('-created_at')[:50]
    return Response({'tasks': [{
        'id': t.id, 'name': t.name, 'source_type': t.source_type,
        'url': t.url, 'keywords': t.keywords, 'max_pages': t.max_pages,
        'status': t.status, 'status_display': t.get_status_display(),
        'pages_crawled': t.pages_crawled, 'items_saved': t.items_saved,
        'error_message': t.error_message,
        'created_at': t.created_at.strftime('%Y-%m-%d %H:%M'),
    } for t in tasks]})


@api_view(['GET'])
def CrawlerTaskDetailView(request, pk):
    """爬虫任务详情"""
    try:
        t = CrawlerTask.objects.get(id=pk)
    except CrawlerTask.DoesNotExist:
        return Response({'error': '任务不存在'}, status=status.HTTP_404_NOT_FOUND)
    items = CrawledItem.objects.filter(task=t).order_by('-created_at')[:100]
    return Response({
        'task': {'id': t.id, 'name': t.name, 'source_type': t.source_type, 'status': t.status,
                 'pages_crawled': t.pages_crawled, 'items_saved': t.items_saved, 'error_message': t.error_message},
        'items': [{'id': i.id, 'title': i.title, 'url': i.url, 'author': i.author, 'is_imported': i.is_imported} for i in items]
    })


@csrf_exempt
@api_view(['POST'])
def create_task(request):
    """创建爬虫任务"""
    data = request.data
    name = data.get('name', '').strip()
    source_type = data.get('source_type', '').strip()
    if not name or not source_type:
        return Response({'error': '任务名称和数据源不能为空'}, status=status.HTTP_400_BAD_REQUEST)
    task = CrawlerTask.objects.create(
        name=name, source_type=source_type, url=data.get('url', ''),
        keywords=data.get('keywords', ''), max_pages=int(data.get('max_pages', 50)), status='pending',
    )
    return Response({'id': task.id, 'name': task.name, 'status': task.status, 'message': '任务创建成功'}, status=status.HTTP_201_CREATED)


@csrf_exempt
@api_view(['POST'])
def run_task(request, pk):
    """运行爬虫任务"""
    try:
        task = CrawlerTask.objects.get(id=pk)
    except CrawlerTask.DoesNotExist:
        return Response({'error': '任务不存在'}, status=status.HTTP_404_NOT_FOUND)
    if task.status == 'running':
        return Response({'error': '任务正在运行中'}, status=status.HTTP_400_BAD_REQUEST)
    thread = threading.Thread(target=_run_spider, args=(task.id,), daemon=True)
    thread.start()
    return Response({'message': '任务已启动', 'task_id': task.id})


@csrf_exempt
@api_view(['POST'])
def stop_task(request, pk):
    """停止爬虫任务"""
    try:
        task = CrawlerTask.objects.get(id=pk)
    except CrawlerTask.DoesNotExist:
        return Response({'error': '任务不存在'}, status=status.HTTP_404_NOT_FOUND)
    if task.id in _running_spiders:
        _running_spiders[task.id].stop()
        del _running_spiders[task.id]
    task.status = 'stopped'
    task.finished_at = timezone.now()
    task.save()
    return Response({'message': '任务已停止'})


@csrf_exempt
@api_view(['POST'])
def import_to_knowledge(request, pk):
    """将爬取数据导入知识库（后台异步）"""
    try:
        task = CrawlerTask.objects.get(id=pk)
    except CrawlerTask.DoesNotExist:
        return Response({'error': '任务不存在'}, status=status.HTTP_404_NOT_FOUND)
    thread = threading.Thread(target=_import_async, args=(pk,), daemon=True)
    thread.start()
    return Response({'message': '导入任务已启动', 'task_id': pk})


@api_view(['GET'])
def DataSourceListView(request):
    """数据源列表"""
    return Response({'sources': get_available_spiders()})


# ========== 内部函数 ==========

def _run_spider(task_id):
    """后台运行爬虫"""
    try:
        task = CrawlerTask.objects.get(id=task_id)
        task.status = 'running'
        task.started_at = timezone.now()
        task.save()

        spider = get_spider(task.source_type, task_id)
        if not spider:
            task.status = 'failed'
            task.error_message = f'不支持的数据源: {task.source_type}，请在 crawler/spiders/__init__.py 中注册'
            task.save()
            return

        _running_spiders[task_id] = spider
        MAX_CONTENT = 50000

        results = spider.crawl(
            url=task.url if task.url else None,
            keywords=task.keywords if task.keywords else None,
            max_pages=task.max_pages,
        )

        # 保存结果
        saved = 0
        for item_data in (results or []):
            try:
                content = item_data.get('content', '')
                if len(content) > MAX_CONTENT:
                    content = content[:MAX_CONTENT] + '...(内容已截断)'
                CrawledItem.objects.create(
                    task=task, title=item_data.get('title', '')[:500],
                    content=content, url=item_data.get('url', '')[:1000],
                    source_type=item_data.get('source_type', task.source_type),
                    author=item_data.get('author', '')[:200],
                    category=item_data.get('category', '')[:200],
                    tags=item_data.get('tags', '')[:500],
                )
                saved += 1
            except Exception as e:
                logger.error(f"保存爬取数据失败: {e}")

        task.items_saved = saved
        task.pages_crawled = spider.crawled_count
        task.finished_at = timezone.now()
        task.status = 'completed' if task.status != 'stopped' else task.status
        task.save()

        if task_id in _running_spiders:
            del _running_spiders[task_id]
        spider.session = None

        logger.info(f"爬虫任务完成: {task.name}, 保存 {saved} 条")
    except Exception as e:
        logger.exception(f"爬虫任务执行失败: {e}")
        try:
            task = CrawlerTask.objects.get(id=task_id)
            task.status = 'failed'
            task.error_message = str(e)
            task.finished_at = timezone.now()
            task.save()
        except Exception:
            pass


def _import_async(pk):
    """后台导入知识库"""
    import gc
    try:
        task = CrawlerTask.objects.get(id=pk)
        items = CrawledItem.objects.filter(task=task, is_imported=False)
        total = items.count()
        imported = 0

        logger.info(f"开始导入知识库: {total} 条待处理")
        from chat.services.rag_service import get_rag_service
        rag = get_rag_service()

        batch = list(items[:10])
        while batch:
            for item in batch:
                try:
                    doc = Document.objects.create(
                        title=item.title[:500], content=item.content,
                        url=item.url[:1000], source_type=item.source_type,
                        category=item.category[:100], tags=item.tags[:500], status='pending',
                    )
                    try:
                        rag.add_knowledge(doc.id)
                    except Exception as e:
                        logger.warning(f"文档处理失败: {e}")
                    item.is_imported = True
                    item.document_id = doc.id
                    item.save()
                    imported += 1
                except Exception as e:
                    logger.error(f"导入条目失败: {e}")
            gc.collect()
            logger.info(f"导入进度: {imported}/{total}")
            batch = list(CrawledItem.objects.filter(task=task, is_imported=False)[:10])

        logger.info(f"知识库导入完成: {imported}/{total}")
    except Exception as e:
        logger.exception(f"知识库导入失败: {e}")