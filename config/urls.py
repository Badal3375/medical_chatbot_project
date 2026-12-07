from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("chat/", include("apps.chatbot.urls")),
    path("history/", include("apps.conversations.urls")),
    path("api/v1/", include("apps.api.urls")),
    path("", include("apps.core.urls")),
]

handler404 = "apps.core.views.error_404"
handler500 = "apps.core.views.error_500"
