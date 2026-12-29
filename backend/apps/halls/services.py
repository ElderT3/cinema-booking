
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Hall, Seat


MAX_HALL_SEATS = 1000


def validate_hall_size(hall):
    if hall.rows * hall.seats_per_row > MAX_HALL_SEATS:
        raise ValidationError(
            f'В кинозале не может быть больше {MAX_HALL_SEATS} мест.'
        )


def seat_has_current_bookings(seat):
    now = timezone.now()

    tickets = seat.tickets.select_related(
        'screening__movie'
    )

    return any(
        ticket.screening.end_time > now
        for ticket in tickets
    )


@transaction.atomic
def create_hall(**hall_data):
    hall = Hall(**hall_data)
    hall.full_clean()
    validate_hall_size(hall)
    hall.save()

    seats = [
        Seat(
            hall=hall,
            row=row,
            number=number,
            seat_type=Seat.SeatType.STANDARD
        )
        for row in range(1, hall.rows + 1)
        for number in range(1, hall.seats_per_row + 1)
    ]

    Seat.objects.bulk_create(seats)

    return hall


@transaction.atomic
def resize_hall(hall_id, rows, seats_per_row):
    hall = Hall.objects.select_for_update().get(pk=hall_id)

    if hall.sales_open:
        raise ValidationError(
            'Закройте продажу билетов перед изменением конфигурации зала.'
        )

    hall.rows = rows
    hall.seats_per_row = seats_per_row
    hall.full_clean()
    validate_hall_size(hall)

    existing_seats = {
        (seat.row, seat.number): seat
        for seat in hall.seats.all()
    }

    required_positions = {
        (row, number)
        for row in range(1, hall.rows + 1)
        for number in range(1, hall.seats_per_row + 1)
    }

    seats_to_delete = [
        seat.id
        for position, seat in existing_seats.items()
        if position not in required_positions
    ]

    if seats_to_delete:
        if Seat.objects.filter(
            id__in=seats_to_delete,
            tickets__isnull=False
        ).exists():
            raise ValidationError(
                'Нельзя удалить места, на которые оформлены билеты.'
            )

        Seat.objects.filter(
            id__in=seats_to_delete
        ).delete()

    new_seats = [
        Seat(
            hall=hall,
            row=row,
            number=number,
            seat_type=Seat.SeatType.STANDARD
        )
        for row, number in sorted(required_positions)
        if (row, number) not in existing_seats
    ]

    Seat.objects.bulk_create(new_seats)

    hall.save(update_fields=['rows', 'seats_per_row'])

    return hall


@transaction.atomic
def update_seat(seat_id, seat_type=None, is_active=None):
    hall_id = Seat.objects.values_list(
        'hall_id', flat=True
    ).get(pk=seat_id)

    hall = Hall.objects.select_for_update().get(pk=hall_id)

    seat = Seat.objects.select_for_update().get(
        pk=seat_id,
        hall=hall
    )

    if hall.sales_open:
        raise ValidationError(
            'Закройте продажу билетов перед настройкой мест.'
        )

    type_changed = (
        seat_type is not None
        and seat_type != seat.seat_type
    )

    seat_disabled = (
        is_active is False
        and seat.is_active
    )

    if type_changed or seat_disabled:
        if seat_has_current_bookings(seat):
            raise ValidationError(
                'Нельзя изменить категорию или отключить место, '
                'на которое оформлены билеты на незавершённые сеансы.'
            )

    if seat_type is not None:
        seat.seat_type = seat_type

    if is_active is not None:
        seat.is_active = is_active

    seat.full_clean()
    seat.save()

    return seat


@transaction.atomic
def update_hall_prices(hall_id, price_standard, price_vip):
    hall = Hall.objects.select_for_update().get(pk=hall_id)

    hall.price_standard = price_standard
    hall.price_vip = price_vip

    hall.full_clean()
    hall.save(update_fields=['price_standard', 'price_vip'])

    return hall


@transaction.atomic
def set_hall_sales(hall_id, sales_open):
    hall = Hall.objects.select_for_update().get(pk=hall_id)

    if sales_open:
        if not hall.is_active:
            raise ValidationError(
                'Нельзя открыть продажу билетов в неактивном зале.'
            )

        if not hall.seats.filter(is_active=True).exists():
            raise ValidationError(
                'В кинозале отсутствуют доступные места.'
            )

    hall.sales_open = sales_open
    hall.full_clean()
    hall.save(update_fields=['sales_open'])

    return hall
