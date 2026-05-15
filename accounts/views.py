"""Accounts App 视图 - 用户认证"""
import time
import random
import hashlib
import logging

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

logger = logging.getLogger('chat')

# 注册限流：记录IP的注册尝试
_register_attempts = {}  # ip -> [(timestamp, ...)]


def _generate_captcha():
    """生成数学验证码"""
    ops = [('+', lambda a, b: a + b), ('-', lambda a, b: a - b), ('×', lambda a, b: a * b)]
    op_name, op_func = random.choice(ops)
    
    if op_name == '×':
        a, b = random.randint(2, 12), random.randint(2, 12)
    elif op_name == '-':
        a = random.randint(10, 50)
        b = random.randint(1, a)
    else:
        a, b = random.randint(1, 50), random.randint(1, 50)
    
    answer = op_func(a, b)
    question = f"{a} {op_name} {b} = ?"
    
    # 生成验证token（将答案哈希存入session）
    salt = str(random.randint(1000, 9999))
    token = hashlib.md5(f"{answer}{salt}".encode()).hexdigest()
    
    return question, answer, token


def _check_rate_limit(ip):
    """检查IP注册频率限制"""
    now = time.time()
    window = 3600  # 1小时窗口
    max_attempts = 5  # 最多5次注册尝试
    
    if ip not in _register_attempts:
        _register_attempts[ip] = []
    
    # 清理过期记录
    _register_attempts[ip] = [t for t in _register_attempts[ip] if now - t < window]
    
    if len(_register_attempts[ip]) >= max_attempts:
        return False, f"注册尝试过于频繁，请{window // 60}分钟后再试"
    
    return True, ""


def login_view(request):
    """登录页面"""
    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            logger.info(f"用户登录成功: {username}")
            next_url = request.GET.get('next', '/')
            return redirect(next_url)
        else:
            return render(request, 'login.html', {'error': '用户名或密码错误'})

    return render(request, 'login.html')


def register_view(request):
    """注册页面"""
    if request.user.is_authenticated:
        return redirect('/')

    # 生成验证码
    captcha_q, captcha_answer, captcha_token = _generate_captcha()
    request.session['captcha_answer'] = str(captcha_answer)
    request.session['captcha_token'] = captcha_token
    request.session['captcha_time'] = time.time()

    if request.method == 'POST':
        ip = _get_client_ip(request)
        
        # 1. 频率限制检查
        allowed, limit_msg = _check_rate_limit(ip)
        if not allowed:
            return render(request, 'register.html', {
                'error': limit_msg,
                'captcha_q': captcha_q,
            })

        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')
        captcha_input = request.POST.get('captcha_answer', '').strip()

        # 2. 验证码检查
        session_answer = request.session.get('captcha_answer', '')
        session_time = request.session.get('captcha_time', 0)
        
        if time.time() - session_time > 300:  # 5分钟过期
            captcha_q, _, _ = _generate_captcha()
            return render(request, 'register.html', {
                'error': '验证码已过期，请重新获取',
                'captcha_q': captcha_q,
                'username': username,
                'email': email,
            })

        if captcha_input != session_answer:
            # 验证码错误，重新生成
            captcha_q, captcha_answer, captcha_token = _generate_captcha()
            request.session['captcha_answer'] = str(captcha_answer)
            request.session['captcha_token'] = captcha_token
            return render(request, 'register.html', {
                'error': '验证码错误',
                'captcha_q': captcha_q,
                'username': username,
                'email': email,
            })

        # 3. 表单验证
        errors = []
        if not username or len(username) < 3 or len(username) > 20:
            errors.append('用户名长度需在3-20个字符之间')
        if not username.replace('_', '').isalnum():
            errors.append('用户名只能包含字母、数字和下划线')
        if not email:
            errors.append('邮箱不能为空')
        if len(password) < 8:
            errors.append('密码长度至少8位')
        if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            errors.append('密码需包含字母和数字')
        if password != password2:
            errors.append('两次输入的密码不一致')
        if User.objects.filter(username=username).exists():
            errors.append('用户名已被注册')
        if User.objects.filter(email=email).exists():
            errors.append('邮箱已被注册')

        if errors:
            captcha_q, captcha_answer, captcha_token = _generate_captcha()
            request.session['captcha_answer'] = str(captcha_answer)
            request.session['captcha_token'] = captcha_token
            return render(request, 'register.html', {
                'error': '；'.join(errors),
                'captcha_q': captcha_q,
                'username': username,
                'email': email,
            })

        # 4. 创建用户
        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
            )
            # 记录注册尝试
            _register_attempts.setdefault(ip, []).append(time.time())
            
            logger.info(f"新用户注册成功: {username} ({ip})")
            
            # 自动登录
            login(request, user)
            return redirect('/')

        except Exception as e:
            logger.exception(f"注册失败: {e}")
            captcha_q, _, _ = _generate_captcha()
            return render(request, 'register.html', {
                'error': f'注册失败: {str(e)}',
                'captcha_q': captcha_q,
                'username': username,
                'email': email,
            })

    return render(request, 'register.html', {'captcha_q': captcha_q})


def logout_view(request):
    """登出"""
    logout(request)
    return redirect('/accounts/login/')


@csrf_exempt
@require_http_methods(["GET"])
def user_info(request):
    """获取当前用户信息"""
    if request.user.is_authenticated:
        return JsonResponse({
            'authenticated': True,
            'username': request.user.username,
            'email': request.user.email,
            'is_staff': request.user.is_staff,
            'is_superuser': request.user.is_superuser,
            'date_joined': request.user.date_joined.strftime('%Y-%m-%d %H:%M'),
        })
    else:
        return JsonResponse({'authenticated': False})


def _get_client_ip(request):
    """获取客户端IP"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')