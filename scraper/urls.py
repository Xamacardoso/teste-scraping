from django.urls import path
from scraper import views

app_name = 'scraper'

urlpatterns = [
    # General scraper routes
    path('', views.scraper_home, name='scraper_home'),
    
    # Mining execution route
    path('mining/run/', views.run_mining, name='run_mining'),
    path('materia/<int:pk>/', views.get_materia_detail, name='get_materia_detail'),
]
