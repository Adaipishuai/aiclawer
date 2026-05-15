"""Chat App 视图"""
import json
import logging

from django.shortcuts import render, redirect
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required

logger = logging.getLogger('chat')


@login_required(login_url='/accounts/login/')
def chat_page(request):
    """聊天页面 - 需要登录"""
    return render(request, 'chat/chat.html')


@csrf_exempt
@require_http_methods(["POST"])
def send_message(request):
    """发送消息API"""
    try:
        data = json.loads(request.body)
        message = data.get('message', '').strip()
        use_knowledge = data.get('use_knowledge', True)
        stream = data.get('stream', False)

        if not message:
            return JsonResponse({'error': '消息不能为空'}, status=400)

        # 获取会话历史
        history = request.session.get('chat_history', [])

        if use_knowledge:
            # 使用RAG流程
            try:
                from chat.services.rag_service import get_rag_service
                rag = get_rag_service()

                if stream:
                    def generate():
                        for chunk in rag.chat_stream(message, history):
                            yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
                        yield "data: [DONE]\n\n"

                    response = StreamingHttpResponse(generate(), content_type='text/event-stream')
                    response['Cache-Control'] = 'no-cache'
                    response['X-Accel-Buffering'] = 'no'
                    return response
                else:
                    result = rag.chat(message, history)
                    answer = result['answer']
                    sources = result.get('sources', [])
            except Exception as e:
                logger.warning(f"RAG流程失败，回退到普通对话: {e}")
                from chat.services.llm_service import get_llm_service
                llm = get_llm_service()
                answer = llm.chat_with_system(
                    system_prompt="你是一个专业的编程助手，请用中文回答用户的编程问题。",
                    user_message=message,
                    history=history
                )
                sources = []
        else:
            # 普通对话
            from chat.services.llm_service import get_llm_service
            llm = get_llm_service()

            if stream:
                def generate():
                    for chunk in llm.chat(
                        messages=[
                            {'role': 'system', 'content': '你是一个专业的编程助手，请用中文回答用户的编程问题。'},
                            *history,
                            {'role': 'user', 'content': message}
                        ],
                        stream=True
                    ):
                        yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"

                response = StreamingHttpResponse(generate(), content_type='text/event-stream')
                response['Cache-Control'] = 'no-cache'
                response['X-Accel-Buffering'] = 'no'
                return response
            else:
                answer = llm.chat_with_system(
                    system_prompt="你是一个专业的编程助手，请用中文回答用户的编程问题。",
                    user_message=message,
                    history=history
                )
                sources = []

        # 更新会话历史
        history.append({'role': 'user', 'content': message})
        history.append({'role': 'assistant', 'content': answer})
        # 保留最近20条消息
        if len(history) > 20:
            history = history[-20:]
        request.session['chat_history'] = history

        return JsonResponse({
            'answer': answer,
            'sources': sources,
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': '请求格式错误'}, status=400)
    except Exception as e:
        logger.exception(f"发送消息失败: {e}")
        return JsonResponse({'error': f'服务器错误: {str(e)}'}, status=500)


@require_http_methods(["GET"])
def get_history(request):
    """获取聊天历史"""
    history = request.session.get('chat_history', [])
    return JsonResponse({'history': history})


@csrf_exempt
@require_http_methods(["POST"])
def clear_history(request):
    """清空聊天历史"""
    request.session['chat_history'] = []
    return JsonResponse({'message': '历史已清空'})