from django.contrib import admin
from django.urls import path
from core import views

urlpatterns = [
    path('admin/', admin.site.urls),
    # Pages
    path('',                           views.home,             name='home'),
    path('markets/',                   views.markets,          name='markets'),
    path('live/',                      views.live_prices,      name='live_prices'),
    path('coin/<str:coin_id>/',        views.coin_detail,      name='coin_detail'),
    path('watchlist/',                 views.watchlist,        name='watchlist'),
    path('watchlist/toggle/',          views.watchlist_toggle, name='watchlist_toggle'),
    path('portfolio/',                 views.portfolio,        name='portfolio'),
    path('portfolio/add/',             views.portfolio_add,    name='portfolio_add'),
    path('portfolio/delete/<int:pk>/', views.portfolio_delete, name='portfolio_delete'),
    path('news/',                      views.news,             name='news'),
    # JSON API
    path('api/prices/',                views.api_prices,       name='api_prices'),
    path('api/ticker/',                views.api_ticker,       name='api_ticker'),
    path('api/status/',                views.api_status,       name='api_status'),
    # Auth
    path('register/',                  views.register,         name='register'),
    path('login/',                     views.login_view,       name='login'),
    path('logout/',                    views.logout_view,      name='logout'),
]
