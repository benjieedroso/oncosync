from django.urls import path
from . import views

urlpatterns = [
    path('', views.case_list, name='case_list'),
    path('cases/new/', views.case_create, name='case_create'),
    path('cases/<int:pk>/', views.case_detail, name='case_detail'),
    path('cases/<int:pk>/edit/', views.case_edit, name='case_edit'),
    path('cases/<int:pk>/type/', views.case_select_type, name='case_select_type'),
    path('cases/<int:pk>/markers/', views.case_markers, name='case_markers'),
    path('cases/<int:pk>/delete/', views.case_delete, name='case_delete'),
    path('cases/<int:pk>/print/', views.case_print, name='case_print'),
    path('cases/<int:pk>/markers/add/', views.marker_add, name='marker_add'),
    path('cases/<int:pk>/markers/<int:marker_id>/delete/', views.marker_delete, name='marker_delete'),
    path('cases/<int:pk>/markers/list/<str:image_key>/', views.marker_list_partial, name='marker_list_partial'),
    path('share/<uuid:token>/', views.case_share, name='case_share'),
    path('users/', views.user_management, name='user_management'),
    path('users/<int:pk>/delete/', views.user_delete, name='user_delete'),
    path('notifications/<int:pk>/read/', views.notification_mark_read, name='notification_mark_read'),
    path('notifications/read-all/', views.notification_mark_all_read, name='notification_mark_all_read'),
    path('notifications/<int:pk>/delete/', views.notification_delete, name='notification_delete'),
]
