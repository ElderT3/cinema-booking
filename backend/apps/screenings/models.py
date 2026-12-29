
from datetime import timedelta

from django.db import models

from apps.halls.models import Hall
from apps.movies.models import Movie


class Screening(models.Model):
    movie = models.ForeignKey(
        Movie,
        on_delete=models.PROTECT,
        related_name='screenings',
        verbose_name='Фильм'
    )
    hall = models.ForeignKey(
        Hall,
        on_delete=models.PROTECT,
        related_name='screenings',
        verbose_name='Кинозал'
    )
    start_time = models.DateTimeField(
        verbose_name='Дата и время начала'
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
        verbose_name = 'Киносеанс'
        verbose_name_plural = 'Киносеансы'
        ordering = ['start_time']
        constraints = [
            models.UniqueConstraint(
                fields=['hall', 'start_time'],
                name='unique_screening_start_in_hall'
            ),
        ]

    @property
    def end_time(self):
        return self.start_time + timedelta(
            minutes=self.movie.duration
        )

    def __str__(self):
        return (
            f'{self.movie.title} — '
            f'{self.hall.name} — '
            f'{self.start_time:%d.%m.%Y %H:%M}'
        )
