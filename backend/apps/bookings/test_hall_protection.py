
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.halls.models import Seat
from apps.halls.services import (
    resize_hall,
    update_seat,
    update_hall_prices,
    set_hall_sales,
)

from .services import create_booking
from .tests import BookingTestBase


class HallBookingProtectionTests(BookingTestBase):

    def test_cannot_remove_booked_seat(self):
        seat = self.hall.seats.get(
            row=5,
            number=8
        )

        create_booking(
            self.screening.id,
            [seat.id]
        )

        set_hall_sales(self.hall.id, False)

        with self.assertRaises(ValidationError):
            resize_hall(
                self.hall.id,
                rows=4,
                seats_per_row=8
            )

        self.hall.refresh_from_db()

        self.assertEqual(self.hall.rows, 5)
        self.assertEqual(self.hall.seats.count(), 40)

        self.assertTrue(
            Seat.objects.filter(pk=seat.id).exists()
        )

    def test_cannot_disable_booked_seat(self):
        self.book_standard_seat()

        set_hall_sales(self.hall.id, False)

        with self.assertRaises(ValidationError):
            update_seat(
                self.standard_seat.id,
                is_active=False
            )

        self.standard_seat.refresh_from_db()

        self.assertTrue(
            self.standard_seat.is_active
        )

    def test_cannot_change_booked_seat_type(self):
        self.book_standard_seat()

        set_hall_sales(self.hall.id, False)

        with self.assertRaises(ValidationError):
            update_seat(
                self.standard_seat.id,
                seat_type=Seat.SeatType.VIP
            )

        self.standard_seat.refresh_from_db()

        self.assertEqual(
            self.standard_seat.seat_type,
            Seat.SeatType.STANDARD
        )

    def test_can_update_unbooked_seat(self):
        self.book_standard_seat()

        set_hall_sales(self.hall.id, False)

        seat = update_seat(
            self.vip_seat.id,
            seat_type=Seat.SeatType.STANDARD,
            is_active=False
        )

        self.assertFalse(seat.is_active)

        self.assertEqual(
            seat.seat_type,
            Seat.SeatType.STANDARD
        )

    def test_can_expand_hall_with_bookings(self):
        self.book_standard_seat()

        set_hall_sales(self.hall.id, False)

        hall = resize_hall(
            self.hall.id,
            rows=6,
            seats_per_row=8
        )

        self.assertEqual(hall.rows, 6)
        self.assertEqual(hall.seats.count(), 48)

        self.assertTrue(
            hall.seats.filter(
                pk=self.standard_seat.id
            ).exists()
        )

    def test_can_change_prices_with_bookings(self):
        booking = self.book_standard_seat()

        hall = update_hall_prices(
            self.hall.id,
            Decimal('300.00'),
            Decimal('450.00')
        )

        self.assertEqual(
            hall.price_standard,
            Decimal('300.00')
        )

        self.assertEqual(
            hall.price_vip,
            Decimal('450.00')
        )

        self.assertEqual(
            booking.total_price,
            Decimal('250.00')
        )

    def test_can_update_seat_after_screening_finished(self):
        self.book_standard_seat()

        self.screening.start_time = (
            timezone.now() - timedelta(hours=3)
        )

        self.screening.save(
            update_fields=['start_time']
        )

        set_hall_sales(self.hall.id, False)

        seat = update_seat(
            self.standard_seat.id,
            seat_type=Seat.SeatType.VIP,
            is_active=False
        )

        self.assertFalse(seat.is_active)

        self.assertEqual(
            seat.seat_type,
            Seat.SeatType.VIP
        )

    def test_cannot_disable_seat_during_screening(self):
        self.book_standard_seat()

        self.screening.start_time = (
            timezone.now() - timedelta(minutes=30)
        )

        self.screening.save(
            update_fields=['start_time']
        )

        set_hall_sales(self.hall.id, False)

        with self.assertRaises(ValidationError):
            update_seat(
                self.standard_seat.id,
                is_active=False
            )

        self.standard_seat.refresh_from_db()

        self.assertTrue(
            self.standard_seat.is_active
        )
