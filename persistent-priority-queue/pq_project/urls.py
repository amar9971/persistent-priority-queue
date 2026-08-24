from django.urls import include, path

urlpatterns = [
    path("", include("pq_ui.urls")),
]
