
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Hall, Seat
from .services import (
    create_hall,
    resize_hall,
    update_seat,
    update_hall_prices,
    set_hall_sales,
)


class HallServiceTests(TestCase):

    def setUp(self):
        self.hall = create_hall(
            name='Test Hall',
            rows=5,
            seats_per_row=8,
            price_standard=250,
            price_vip=350
        )

    def test_create_hall(self):
        self.assertEqual(self.hall.seats.count(), 40)
        self.assertEqual(
            self.hall.seats.filter(
                seat_type=Seat.SeatType.STANDARD
            ).count(),
            40
        )
        self.assertFalse(self.hall.sales_open)

    def test_duplicate_hall_name(self):
        with self.assertRaises(ValidationError):
            create_hall(name='Test Hall')

    def test_invalid_hall_size(self):
        with self.assertRaises(ValidationError):
            create_hall(
                name='Invalid Hall',
                rows=0,
                seats_per_row=8
            )

    def test_maximum_hall_size(self):
        with self.assertRaises(ValidationError):
            create_hall(
                name='Large Hall',
                rows=100,
                seats_per_row=100
            )

        self.assertFalse(
            Hall.objects.filter(name='Large Hall').exists()
        )

    def test_expand_hall(self):
        resize_hall(self.hall.id, 6, 10)

        self.hall.refresh_from_db()

        self.assertEqual(self.hall.rows, 6)
        self.assertEqual(self.hall.seats_per_row, 10)
        self.assertEqual(self.hall.seats.count(), 60)

    def test_reduce_hall(self):
        resize_hall(self.hall.id, 3, 4)

        self.hall.refresh_from_db()

        self.assertEqual(self.hall.rows, 3)
        self.assertEqual(self.hall.seats_per_row, 4)
        self.assertEqual(self.hall.seats.count(), 12)

        self.assertFalse(
            self.hall.seats.filter(row__gt=3).exists()
        )
        self.assertFalse(
            self.hall.seats.filter(number__gt=4).exists()
        )

    def test_preserve_seat_after_resize(self):
        seat = self.hall.seats.get(row=2, number=2)

        update_seat(
            seat.id,
            seat_type=Seat.SeatType.VIP,
            is_active=False
        )

        resize_hall(self.hall.id, 6, 10)

        seat.refresh_from_db()

        self.assertEqual(seat.seat_type, Seat.SeatType.VIP)
        self.assertFalse(seat.is_active)

    def test_update_seat_type(self):
        seat = self.hall.seats.get(row=1, number=1)

        update_seat(seat.id, seat_type=Seat.SeatType.VIP)

        seat.refresh_from_db()

        self.assertEqual(seat.seat_type, Seat.SeatType.VIP)

    def test_invalid_seat_type(self):
        seat = self.hall.seats.get(row=1, number=1)

        with self.assertRaises(ValidationError):
            update_seat(seat.id, seat_type='invalid')

        seat.refresh_from_db()

        self.assertEqual(
            seat.seat_type,
            Seat.SeatType.STANDARD
        )

    def test_disable_seat(self):
        seat = self.hall.seats.get(row=1, number=1)

        update_seat(seat.id, is_active=False)

        seat.refresh_from_db()

        self.assertFalse(seat.is_active)

    def test_update_prices(self):
        update_hall_prices(self.hall.id, 300, 500)

        self.hall.refresh_from_db()

        self.assertEqual(
            self.hall.price_standard,
            Decimal('300.00')
        )
        self.assertEqual(
            self.hall.price_vip,
            Decimal('500.00')
        )

    def test_negative_price(self):
        with self.assertRaises(ValidationError):
            update_hall_prices(self.hall.id, -100, 500)

        self.hall.refresh_from_db()

        self.assertEqual(
            self.hall.price_standard,
            Decimal('250.00')
        )

    def test_open_sales(self):
        set_hall_sales(self.hall.id, True)

        self.hall.refresh_from_db()

        self.assertTrue(self.hall.sales_open)

    def test_close_sales(self):
        set_hall_sales(self.hall.id, True)
        set_hall_sales(self.hall.id, False)

        self.hall.refresh_from_db()

        self.assertFalse(self.hall.sales_open)

    def test_resize_with_open_sales(self):
        set_hall_sales(self.hall.id, True)

        with self.assertRaises(ValidationError):
            resize_hall(self.hall.id, 6, 10)

        self.hall.refresh_from_db()

        self.assertEqual(self.hall.seats.count(), 40)

    def test_update_seat_with_open_sales(self):
        seat = self.hall.seats.get(row=1, number=1)

        set_hall_sales(self.hall.id, True)

        with self.assertRaises(ValidationError):
            update_seat(seat.id, is_active=False)

    def test_open_sales_inactive_hall(self):
        self.hall.is_active = False
        self.hall.save(update_fields=['is_active'])

        with self.assertRaises(ValidationError):
            set_hall_sales(self.hall.id, True)

    def test_open_sales_without_active_seats(self):
        self.hall.seats.update(is_active=False)

        with self.assertRaises(ValidationError):
            set_hall_sales(self.hall.id, True)


class SeatValidationTests(TestCase):

    def setUp(self):
        self.hall = create_hall(
            name='Validation Hall',
            rows=5,
            seats_per_row=8
        )

    def test_valid_seat(self):
        seat = self.hall.seats.get(row=3, number=5)
        seat.full_clean()

    def test_invalid_row(self):
        seat = Seat(hall=self.hall, row=6, number=1)

        with self.assertRaises(ValidationError):
            seat.full_clean()

    def test_invalid_number(self):
        seat = Seat(hall=self.hall, row=1, number=9)

        with self.assertRaises(ValidationError):
            seat.full_clean()

    def test_duplicate_seat(self):
        seat = Seat(hall=self.hall, row=1, number=1)

        with self.assertRaises(ValidationError):
            seat.full_clean()
