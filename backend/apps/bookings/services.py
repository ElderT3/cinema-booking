
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.halls.models import Hall, Seat
from apps.movies.models import Movie
from apps.screenings.models import Screening

from .models import Booking, Ticket


@transaction.atomic
def create_booking(screening_id, seat_ids):
    seat_ids = list(seat_ids)

    if not seat_ids:
        raise ValidationError(
            'Необходимо выбрать хотя бы одно место.'
        )

    if len(seat_ids) != len(set(seat_ids)):
        raise ValidationError(
            'В списке присутствуют повторяющиеся места.'
        )

    screening = Screening.objects.select_for_update().get(
        pk=screening_id
    )

    movie = Movie.objects.select_for_update().get(
        pk=screening.movie_id
    )

    hall = Hall.objects.select_for_update().get(
        pk=screening.hall_id
    )

    if screening.start_time <= timezone.now():
        raise ValidationError(
            'Киносеанс уже начался.'
        )

    if not screening.is_active:
        raise ValidationError(
            'Киносеанс неактивен.'
        )

    if not movie.is_active:
        raise ValidationError(
            'Фильм неактивен.'
        )

    if not hall.is_active:
        raise ValidationError(
            'Кинозал неактивен.'
        )

    if not hall.sales_open:
        raise ValidationError(
            'Продажа билетов закрыта.'
        )

    seats = list(
        Seat.objects.select_for_update().filter(
            pk__in=seat_ids,
            hall=hall
        ).order_by('pk')
    )

    if len(seats) != len(seat_ids):
        raise ValidationError(
            'Одно или несколько мест не существуют '
            'или не принадлежат выбранному кинозалу.'
        )

    for seat in seats:
        if not seat.is_active:
            raise ValidationError(
                f'Ряд {seat.row}, место {seat.number} '
                'недоступно для бронирования.'
            )

    if Ticket.objects.filter(
        screening=screening,
        seat_id__in=seat_ids
    ).exists():
        raise ValidationError(
            'Одно или несколько мест уже забронированы.'
        )

    booking = Booking(screening=screening)
    booking.full_clean()
    booking.save()

    tickets = []

    for seat in seats:
        if seat.seat_type == Seat.SeatType.VIP:
            price = hall.price_vip
        else:
            price = hall.price_standard

        ticket = Ticket(
            booking=booking,
            screening=screening,
            seat=seat,
            price=price
        )

        ticket.full_clean()
        tickets.append(ticket)

    try:
        Ticket.objects.bulk_create(tickets)
    except IntegrityError as error:
        if getattr(
            getattr(error.__cause__, 'diag', None),
            'constraint_name',
            None
        ) == 'unique_ticket_seat_per_screening':
            raise ValidationError(
                'Одно или несколько мест уже забронированы.'
            ) from error

        raise

    return booking


def get_booking_by_code(code):
    return Booking.objects.select_related(
        'screening',
        'screening__movie',
        'screening__hall'
    ).prefetch_related(
        'tickets__seat'
    ).get(code=code)


def get_ticket_by_code(code):
    return Ticket.objects.select_related(
        'booking',
        'screening',
        'screening__movie',
        'screening__hall',
        'seat'
    ).get(code=code)


def get_booked_seat_ids(screening_id):
    return list(
        Ticket.objects.filter(
            screening_id=screening_id
        ).values_list(
            'seat_id',
            flat=True
        ).order_by('seat_id')
    )
