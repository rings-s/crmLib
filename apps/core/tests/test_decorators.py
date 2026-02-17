import pytest
from django.test import RequestFactory
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from apps.core.decorators import require_role
from apps.core.choices import ROLE_OWNER, ROLE_CASHIER


@pytest.mark.django_db
class TestRequireRoleDecorator:

    def test_allows_user_with_correct_role(self, owner_user):
        """User with Owner role can access Owner-only view"""
        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = owner_user

        result = test_view(request)
        assert result == "success"

    def test_blocks_user_without_role(self, cashier_user):
        """User without Owner role cannot access Owner-only view"""
        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = cashier_user

        result = test_view(request)
        assert isinstance(result, HttpResponseForbidden)

    def test_allows_user_with_any_of_multiple_roles(self, cashier_user):
        """User with one of allowed roles can access view"""
        @require_role(ROLE_OWNER, ROLE_CASHIER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = cashier_user

        result = test_view(request)
        assert result == "success"

    def test_blocks_anonymous_user(self):
        """Anonymous user redirected to login"""
        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = AnonymousUser()

        result = test_view(request)
        # Should redirect to login
        assert result.status_code == 302
        assert '/accounts/login/' in result.url

    def test_superuser_has_unrestricted_access(self, db):
        """Superuser can access any view regardless of roles"""
        from django.contrib.auth.models import User

        # Create superuser
        superuser = User.objects.create_superuser(
            username='admin',
            password='adminpass',
            email='admin@test.com'
        )

        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = superuser

        result = test_view(request)
        assert result == "success"

    def test_staff_user_has_unrestricted_access(self, db):
        """Staff user can access any view regardless of roles"""
        from django.contrib.auth.models import User

        # Create staff user (not superuser, no groups)
        staff_user = User.objects.create_user(
            username='staff',
            password='staffpass',
            email='staff@test.com'
        )
        staff_user.is_staff = True
        staff_user.save()

        @require_role(ROLE_OWNER)
        def test_view(request):
            return "success"

        factory = RequestFactory()
        request = factory.get('/')
        request.user = staff_user

        result = test_view(request)
        assert result == "success"
