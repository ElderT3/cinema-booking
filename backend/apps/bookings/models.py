
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.halls.models import Seat
from apps.screenings.models import Screening


class Booking(models.Model):
    screening = models.ForeignKey(
        Screening,
        on_delete=models.PROTECT,
        related_name='bookings',
        verbose_name='Киносеанс'
    )
    code = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        verbose_name='Код бронирования'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата бронирования'
    )

    class Meta:
        verbose_name = 'Бронирование'
        verbose_name_plural = 'Бронирования'
        ordering = ['-created_at']

    @property
    def total_price(self):
        return sum(
            (ticket.price for ticket in self.tickets.all()),
            Decimal('0.00')
        )

    def __str__(self):
        return f'Бронирование {self.code}'


class Ticket(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name='tickets',
        verbose_name='Бронирование'
    )
    screening = models.ForeignKey(
        Screening,
        on_delete=models.PROTECT,
        related_name='tickets',
        verbose_name='Киносеанс'
    )
    seat = models.ForeignKey(
        Seat,
        on_delete=models.PROTECT,
        related_name='tickets',
        verbose_name='Зрительское место'
    )
    code = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        verbose_name='Уникальный код билета'
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Стоимость билета'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )

    class Meta:
        verbose_name = 'Билет'
        verbose_name_plural = 'Билеты'
        ordering = ['seat__row', 'seat__number']
        constraints = [
            models.UniqueConstraint(
                fields=['screening', 'seat'],
                name='unique_ticket_seat_per_screening'
            ),
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name='ticket_price_non_negative'
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.booking_id and self.screening_id:
            try:
                if (
                    self.booking.screening_id
                    != self.screening_id
                ):
                    errors['screening'] = (
                        'Киносеанс билета должен совпадать '
                        'с киносеансом бронирования.'
                    )
            except Booking.DoesNotExist:
                errors['booking'] = (
                    'Бронирование не существует.'
                )

        if self.seat_id and self.screening_id:
            try:
                if (
                    self.seat.hall_id
                    != self.screening.hall_id
                ):
                    errors['seat'] = (
                        'Место не принадлежит кинозалу '
                        'выбранного киносеанса.'
                    )
            except Seat.DoesNotExist:
                errors['seat'] = (
                    'Зрительское место не существует.'
                )
            except Screening.DoesNotExist:
                errors['screening'] = (
                    'Киносеанс не существует.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'Билет {self.code}'
