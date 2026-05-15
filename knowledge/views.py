"""Knowledge App 视图"""
import json
import logging

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required, user_passes_test
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from knowledge.models import Document, DocumentChunk, DataSource, SearchLog

logger = logging.getLogger('knowledge')


def admin_required(view_func):
    """管理员权限装饰器"""
    decorated = login_required(user_passes_test(lambda u: u.is_staff)(view_func))
    return decorated


def knowledge_page(request):
    """知识库管理页面 - 仅管理员可访问"""
    if not request.user.is_authenticated:
        return redirect('/accounts/login/?next=/knowledge/')
    if not request.user.is_staff:
        return render(request, '403.html', status=403)
    return render(request, 'knowledge/knowledge.html')


@api_view(['GET', 'POST'])
def DocumentListCreateView(request):
    """文档列表和创建"""
    if request.method == 'GET':
        docs = Document.objects.all().order_by('-created_at')[:100]
        documents = []
        for doc in docs:
            documents.append({
                'id': doc.id,
                'title': doc.title,
                'content': doc.content[:200] + '...' if len(doc.content) > 200 else doc.content,
                'url': doc.url,
                'source_type': doc.source_type,
                'category': doc.category,
                'tags': doc.tags,
                'status': doc.status,
                'status_display': doc.get_status_display(),
                'chunk_count': doc.chunk_count,
                'created_at': doc.created_at.strftime('%Y-%m-%d %H:%M'),
            })
        return Response({'documents': documents})

    elif request.method == 'POST':
        data = request.data
        title = data.get('title', '').strip()
        content = data.get('content', '').strip()

        if not title or not content:
            return Response({'error': '标题和内容不能为空'}, status=status.HTTP_400_BAD_REQUEST)

        doc = Document.objects.create(
            title=title,
            content=content,
            url=data.get('url', ''),
            source_type=data.get('source_type', 'manual'),
            category=data.get('category', ''),
            tags=data.get('tags', ''),
            status='pending',
        )

        # 异步处理文档（分块+向量化）
        try:
            from chat.services.rag_service import get_rag_service
            result = get_rag_service().add_knowledge(doc.id)
            if result.get('success'):
                logger.info(f"文档处理成功: {doc.title}, 分块数: {result.get('chunks_count', 0)}")
            else:
                logger.warning(f"文档处理部分失败: {result.get('error', '未知错误')}")
        except Exception as e:
            logger.exception(f"文档处理失败: {e}")

        return Response({
            'id': doc.id,
            'title': doc.title,
            'status': doc.status,
            'message': '文档添加成功'
        }, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
def DocumentDetailView(request, pk):
    """文档详情、更新、删除"""
    try:
        doc = Document.objects.get(id=pk)
    except Document.DoesNotExist:
        return Response({'error': '文档不存在'}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        return Response({
            'id': doc.id,
            'title': doc.title,
            'content': doc.content,
            'url': doc.url,
            'source_type': doc.source_type,
            'category': doc.category,
            'tags': doc.tags,
            'status': doc.status,
            'chunk_count': doc.chunk_count,
            'created_at': doc.created_at.strftime('%Y-%m-%d %H:%M'),
        })

    elif request.method == 'PUT':
        data = request.data
        doc.title = data.get('title', doc.title)
        doc.content = data.get('content', doc.content)
        doc.url = data.get('url', doc.url)
        doc.source_type = data.get('source_type', doc.source_type)
        doc.category = data.get('category', doc.category)
        doc.tags = data.get('tags', doc.tags)
        doc.save()
        return Response({'message': '更新成功'})

    elif request.method == 'DELETE':
        try:
            from chat.services.rag_service import get_rag_service
            get_rag_service().delete_knowledge(pk)
        except Exception as e:
            logger.warning(f"删除知识库索引失败: {e}")
            # 仍然删除数据库记录
            DocumentChunk.objects.filter(document=doc).delete()
            doc.delete()
        return Response({'message': '删除成功'})


@csrf_exempt
@api_view(['POST'])
def upload_document(request):
    """上传文档到知识库"""
    # TODO: 支持文件上传
    return Response({'message': '文件上传功能开发中'})


@api_view(['GET'])
def search_knowledge(request):
    """搜索知识库"""
    query = request.query_params.get('q', '').strip()
    if not query:
        return Response({'error': '搜索词不能为空'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        from knowledge.services.search_engine import get_hybrid_engine
        engine = get_hybrid_engine()
        results = engine.keyword_search(query, top_k=10)

        return Response({
            'query': query,
            'results': [{
                'chunk_id': r.get('chunk_id'),
                'content': r.get('content', '')[:300],
                'title': r.get('title', ''),
                'score': r.get('score', 0),
            } for r in results],
            'total': len(results),
        })
    except Exception as e:
        logger.exception(f"搜索失败: {e}")
        return Response({'error': f'搜索失败: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def knowledge_stats(request):
    """知识库统计"""
    total_documents = Document.objects.count()
    total_chunks = DocumentChunk.objects.count()

    # 向量库统计
    total_vectors = 0
    try:
        from knowledge.services.vector_store import get_vector_store
        total_vectors = get_vector_store().get_count()
    except Exception:
        pass

    # 按来源统计
    sources = []
    from django.db.models import Count
    source_stats = Document.objects.values('source_type').annotate(count=Count('id')).order_by('-count')
    for s in source_stats:
        sources.append({
            'source_type': s['source_type'],
            'count': s['count'],
        })

    return Response({
        'total_documents': total_documents,
        'total_chunks': total_chunks,
        'total_vectors': total_vectors,
        'sources': sources,
    })