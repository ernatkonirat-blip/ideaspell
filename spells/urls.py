from django.urls import path
from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path('board/', views.ideaspell_board, name='ideaspell_board'),
    path('board/<uuid:pk>/', views.idea_board_pk, name='idea_board'),
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('main/', views.main, name='main'),
    path('create/', views.create_idea, name='create_idea'),
    path('idea/<uuid:pk>/', views.idea_detail, name='idea_detail'),
    path('my-ideas/', views.my_ideas, name='my_ideas'),
    path('receive/<uuid:pk>/', views.receive_idea, name='receive_idea'),
    path('idea/<uuid:pk>/accept/', views.accept_idea, name='accept_idea'),
    path('idea/<uuid:pk>/reject/', views.reject_idea, name='reject_idea'),
    path('idea/<uuid:pk>/modify/', views.modify_idea, name='modify_idea'),
    path('idea/<uuid:pk>/history/', views.idea_history, name='idea_history'),
    path('idea/<uuid:pk>/branch/<uuid:branch_pk>/', views.merge_branch, name='merge_branch'),
    path('idea/<uuid:pk>/revert/<uuid:version_pk>/', views.revert_idea, name='revert_idea'),
    path('idea/<uuid:pk>/journey/', views.idea_journey, name='idea_journey'),
    path('exchange/', views.exchange, name='exchange'),
    path('exchange/pick/<int:index>/', views.exchange_pick, name='exchange_pick'),
    path('exchange/history/', views.exchange_list, name='exchange_list'),
    path('capsule/', views.create_capsule, name='create_capsule'),
    path('hall/', views.hall, name='hall'),
    path('profile/', views.profile, name='profile'),
    path('rules/', views.rules, name='rules'),
    path('notifications/', views.notifications, name='notifications'),
    path('proof/<uuid:pk>/', views.idea_proof, name='idea_proof'),
    path('proof/<uuid:pk>/pdf/', views.idea_proof_pdf, name='idea_proof_pdf'),
]