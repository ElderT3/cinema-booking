
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.halls.models import Hall
from apps.movies.models import Movie

from .models import Screening


def validate_screening(screening):
    screening.full_clean()

    if timezone.is_naive(screening.start_time):
        raise ValidationError(
            'Необходимо указать время с часовым поясом.'
        )

    if screening.start_time <= timezone.now():
        raise ValidationError(
            'Время начала сеанса должно быть в будущем.'
        )

    if not screening.is_active:
        return

    if not screening.hall.is_active:
        raise ValidationError(
            'Кинозал неактивен.'
        )

    if not screening.movie.is_active:
        raise ValidationError(
            'Фильм неактивен.'
        )

    screenings = Screening.objects.filter(
        hall_id=screening.hall_id,
        is_active=True,
        start_time__lt=screening.end_time
    ).select_related('movie')

    if screening.pk:
        screenings = screenings.exclude(
            pk=screening.pk
        )

    for existing_screening in screenings:
        if existing_screening.end_time > screening.start_time:
            raise ValidationError(
                'Киносеанс пересекается с другим '
                'сеансом в этом кинозале.'
            )


def validate_screening_has_no_bookings(screening):
    if screening.bookings.exists():
        raise ValidationError(
            'Нельзя изменить или удалить киносеанс, '
            'для которого уже оформлены бронирования.'
        )


@transaction.atomic
def create_screening(movie_id, hall_id, start_time):
    movie = Movie.objects.select_for_update().get(
        pk=movie_id
    )

    hall = Hall.objects.select_for_update().get(
        pk=hall_id
    )

    screening = Screening(
        movie=movie,
        hall=hall,
        start_time=start_time
    )

    validate_screening(screening)
    screening.save()

    return screening


@transaction.atomic
def update_screening(screening_id, **screening_data):
    allowed_fields = {
        'movie_id',
        'hall_id',
        'start_time',
    }

    if set(screening_data) - allowed_fields:
        raise ValidationError(
            'Переданы недопустимые поля киносеанса.'
        )

    screening = Screening.objects.select_for_update().get(
        pk=screening_id
    )

    if screening.start_time <= timezone.now():
        raise ValidationError(
            'Нельзя редактировать начавшийся сеанс.'
        )

    validate_screening_has_no_bookings(screening)

    movie_id = screening_data.get(
        'movie_id', screening.movie_id
    )

    hall_id = screening_data.get(
        'hall_id', screening.hall_id
    )

    movie = Movie.objects.select_for_update().get(
        pk=movie_id
    )

    halls = {
        hall.pk: hall
        for hall in Hall.objects.select_for_update().filter(
            pk__in=[screening.hall_id, hall_id]
        ).order_by('pk')
    }

    if hall_id not in halls:
        raise ValidationError(
            'Указанный кинозал не существует.'
        )

    screening.movie = movie
    screening.hall = halls[hall_id]

    if 'start_time' in screening_data:
        screening.start_time = screening_data['start_time']

    validate_screening(screening)
    screening.save()

    return screening


@transaction.atomic
def delete_screening(screening_id):
    screening = Screening.objects.select_for_update().get(
        pk=screening_id
    )

    if screening.start_time <= timezone.now():
        raise ValidationError(
            'Нельзя удалить начавшийся сеанс.'
        )

    validate_screening_has_no_bookings(screening)

    screening.delete()


@transaction.atomic
def set_screening_active(screening_id, is_active):
    screening = Screening.objects.select_for_update().get(
        pk=screening_id
    )

    if not is_active:
        validate_screening_has_no_bookings(screening)

    screening.movie = Movie.objects.select_for_update().get(
        pk=screening.movie_id
    )

    screening.hall = Hall.objects.select_for_update().get(
        pk=screening.hall_id
    )

    screening.is_active = is_active

    validate_screening(screening)

    screening.save(
        update_fields=['is_active', 'updated_at']
    )

    return screening
