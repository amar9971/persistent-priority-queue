from django.urls import path

from . import views

app_name = "pq_ui"

urlpatterns = [
    path("", views.index, name="index"),
    path("insert/", views.insert_item, name="insert"),
    path("extract-min/", views.extract_min, name="extract_min"),
    path("extract-max/", views.extract_max, name="extract_max"),
    path("peek/<str:mode>/", views.peek, name="peek"),
    path("update/<str:item_id>/", views.update_item, name="update"),
    path("delete/<str:item_id>/", views.delete_item, name="delete"),
]
