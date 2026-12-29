
from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError


class Hall(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name='Название зала'
    )
    rows = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
        verbose_name='Количество рядов'
    )
    seats_per_row = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
        verbose_name='Количество мест в ряду'
    )
    price_standard = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='Стоимость обычного места'
    )
    price_vip = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='Стоимость VIP-места'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='Активен'
    )
    sales_open = models.BooleanField(
        default=False,
        verbose_name='Продажа билетов открыта'
    )

    class Meta:
        verbose_name = 'Кинозал'
        verbose_name_plural = 'Кинозалы'
        ordering = ['name']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rows__gte=1),
                name='hall_rows_positive'
            ),
            models.CheckConstraint(
                condition=models.Q(seats_per_row__gte=1),
                name='hall_seats_per_row_positive'
            ),
            models.CheckConstraint(
                condition=models.Q(price_standard__gte=0),
                name='hall_standard_price_non_negative'
            ),
            models.CheckConstraint(
                condition=models.Q(price_vip__gte=0),
                name='hall_vip_price_non_negative'
            ),
        ]

    def __str__(self):
        return self.name


class Seat(models.Model):

    class SeatType(models.TextChoices):
        STANDARD = 'standard', 'Обычное'
        VIP = 'vip', 'VIP'

    hall = models.ForeignKey(
        Hall,
        on_delete=models.CASCADE,
        related_name='seats',
        verbose_name='Кинозал'
    )
    row = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Ряд'
    )
    number = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Номер места'
    )
    seat_type = models.CharField(
        max_length=10,
        choices=SeatType.choices,
        default=SeatType.STANDARD,
        verbose_name='Тип места'
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name='Место доступно'
    )

    class Meta:
        verbose_name = 'Зрительское место'
        verbose_name_plural = 'Зрительские места'
        ordering = ['hall', 'row', 'number']
        constraints = [
            models.UniqueConstraint(
                fields=['hall', 'row', 'number'],
                name='unique_seat_in_hall'
            ),
            models.CheckConstraint(
                condition=models.Q(row__gte=1),
                name='seat_row_positive'
            ),
            models.CheckConstraint(
                condition=models.Q(number__gte=1),
                name='seat_number_positive'
            ),
            models.CheckConstraint(
                condition=models.Q(
                    seat_type__in=['standard', 'vip']
                ),
                name='seat_type_valid'
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.hall_id:
            try:
                hall = self.hall
            except Hall.DoesNotExist:
                raise ValidationError({
                    'hall': 'Указанный кинозал не существует.'
                })

            if self.row is not None and self.row > hall.rows:
                errors['row'] = (
                    'Номер ряда превышает количество рядов в зале.'
                )

            if (
                self.number is not None
                and self.number > hall.seats_per_row
            ):
                errors['number'] = (
                    'Номер места превышает количество мест в ряду.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f'{self.hall.name}: '
            f'ряд {self.row}, место {self.number}'
        )
