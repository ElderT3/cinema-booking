
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Movie


@transaction.atomic
def create_movie(**movie_data):
    movie = Movie(**movie_data)
    movie.full_clean()
    movie.save()

    return movie


@transaction.atomic
def update_movie(movie_id, **movie_data):
    movie = Movie.objects.select_for_update().get(
        pk=movie_id
    )

    allowed_fields = {
        'title',
        'description',
        'duration',
        'country',
        'poster',
    }

    if set(movie_data) - allowed_fields:
        raise ValidationError(
            'Переданы недопустимые поля фильма.'
        )

    if (
        'duration' in movie_data
        and movie_data['duration'] != movie.duration
        and movie.screenings.exists()
    ):
        raise ValidationError(
            'Нельзя изменить продолжительность фильма, '
            'для которого уже созданы киносеансы.'
        )

    for field, value in movie_data.items():
        setattr(movie, field, value)

    movie.full_clean()
    movie.save()

    return movie


@transaction.atomic
def delete_movie(movie_id):
    movie = Movie.objects.select_for_update().get(
        pk=movie_id
    )

    if movie.screenings.exists():
        raise ValidationError(
            'Нельзя удалить фильм, '
            'для которого созданы киносеансы.'
        )

    movie.delete()


@transaction.atomic
def set_movie_active(movie_id, is_active):
    movie = Movie.objects.select_for_update().get(
        pk=movie_id
    )

    movie.is_active = is_active
    movie.full_clean()
    movie.save(update_fields=['is_active', 'updated_at'])

    return movie
