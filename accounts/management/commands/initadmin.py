"""
初始化管理员账号
用法: python manage.py initadmin
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User


class Command(BaseCommand):
    help = '创建默认管理员账号 (admin / admin123)'

    def handle(self, *args, **options):
        username = 'admin'
        password = 'admin123'
        email = 'admin@aiclawer.com'

        if User.objects.filter(username=username).exists():
            self.stdout.write(self.style.WARNING(f'管理员账号 {username} 已存在'))
        else:
            User.objects.create_superuser(
                username=username,
                password=password,
                email=email,
            )
            self.stdout.write(self.style.SUCCESS(f'管理员账号创建成功: {username} / {password}'))

        # 创建一个普通用户
        normal_user = 'user'
        normal_pass = 'user123'
        if User.objects.filter(username=normal_user).exists():
            self.stdout.write(self.style.WARNING(f'普通用户 {normal_user} 已存在'))
        else:
            User.objects.create_user(
                username=normal_user,
                password=normal_pass,
                email='user@aiclawer.com',
            )
            self.stdout.write(self.style.SUCCESS(f'普通用户创建成功: {normal_user} / {normal_pass}'))