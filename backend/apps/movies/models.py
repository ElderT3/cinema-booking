
from django.db import models
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)


class Movie(models.Model):
    title = models.CharField(
        max_length=255,
        verbose_name='Название фильма'
    )
    description = models.TextField(
        verbose_name='Описание фильма'
    )
    duration = models.PositiveIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(600),
        ],
        verbose_name='Продолжительность в минутах'
    )
    country = models.CharField(
        max_length=150,
        blank=True,
        verbose_name='Страна производства'
    )
    poster = models.ImageField(
        upload_to='movies/posters/',
        blank=True,
        verbose_name='Постер фильма'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='Активен'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата обновления'
    )

    class Meta:
        verbose_name = 'Фильм'
        verbose_name_plural = 'Фильмы'
        ordering = ['title']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    duration__gte=1,
                    duration__lte=600
                ),
                name='movie_duration_valid'
            ),
        ]

    def __str__(self):
        return self.title
