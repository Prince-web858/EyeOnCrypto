from django.db import models
from django.contrib.auth.models import User


class Watchlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='watchlist')
    coin_id = models.CharField(max_length=100)
    coin_name = models.CharField(max_length=100)
    coin_symbol = models.CharField(max_length=20)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'coin_id')
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.user.username} -> {self.coin_name}"


class PortfolioEntry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='portfolio')
    coin_id = models.CharField(max_length=100)
    coin_name = models.CharField(max_length=100)
    coin_symbol = models.CharField(max_length=20)
    quantity = models.DecimalField(max_digits=20, decimal_places=8)
    buy_price = models.DecimalField(max_digits=20, decimal_places=2)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-added_at']

    def __str__(self):
        return f"{self.user.username} -> {self.quantity} {self.coin_symbol}"

    @property
    def invested(self):
        return float(self.quantity) * float(self.buy_price)
