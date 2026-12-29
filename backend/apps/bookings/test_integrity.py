
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import close_old_connections, connections
from django.test import TransactionTestCase
from django.utils import timezone

from apps.halls.services import (
    create_hall,
    set_hall_sales,
)
from apps.movies.services import create_movie
from apps.screenings.services import (
    create_screening,
    update_screening,
    delete_screening,
    set_screening_active,
)

from .models import Booking, Ticket
from .services import create_booking
from .tests import BookingTestBase


class BookingProtectionTests(BookingTestBase):

    def setUp(self):
        super().setUp()

        self.booking = self.book_standard_seat()

    def test_cannot_change_booked_screening_time(self):
        with self.assertRaises(ValidationError):
            update_screening(
                self.screening.id,
                start_time=(
                    self.start_time + timedelta(hours=3)
                )
            )

        self.screening.refresh_from_db()

        self.assertEqual(
            self.screening.start_time,
            self.start_time
        )

    def test_cannot_change_booked_screening_hall(self):
        second_hall = create_hall(
            name='Second Hall',
            rows=5,
            seats_per_row=8
        )

        with self.assertRaises(ValidationError):
            update_screening(
                self.screening.id,
                hall_id=second_hall.id
            )

        self.screening.refresh_from_db()

        self.assertEqual(
            self.screening.hall_id,
            self.hall.id
        )

    def test_cannot_change_booked_screening_movie(self):
        second_movie = create_movie(
            title='Second Movie',
            description='Description',
            duration=90
        )

        with self.assertRaises(ValidationError):
            update_screening(
                self.screening.id,
                movie_id=second_movie.id
            )

        self.screening.refresh_from_db()

        self.assertEqual(
            self.screening.movie_id,
            self.movie.id
        )

    def test_cannot_delete_booked_screening(self):
        with self.assertRaises(ValidationError):
            delete_screening(
                self.screening.id
            )

    def test_cannot_deactivate_booked_screening(self):
        with self.assertRaises(ValidationError):
            set_screening_active(
                self.screening.id,
                False
            )

        self.screening.refresh_from_db()

        self.assertTrue(
            self.screening.is_active
        )


class BookingAtomicityTests(BookingTestBase):

    def test_rollback_after_booking_created(self):
        original_bulk_create = Ticket.objects.bulk_create

        def create_tickets_then_fail(tickets):
            original_bulk_create(tickets)

            self.assertEqual(
                Booking.objects.count(),
                1
            )

            self.assertEqual(
                Ticket.objects.count(),
                2
            )

            raise RuntimeError(
                'Simulated ticket creation failure'
            )

        with patch(
            'apps.bookings.services.Ticket.objects.bulk_create',
            side_effect=create_tickets_then_fail
        ):
            with self.assertRaises(RuntimeError):
                create_booking(
                    self.screening.id,
                    [
                        self.standard_seat.id,
                        self.vip_seat.id,
                    ]
                )

        self.assertEqual(
            Booking.objects.count(),
            0
        )

        self.assertEqual(
            Ticket.objects.count(),
            0
        )


class ConcurrentBookingTests(TransactionTestCase):

    def setUp(self):
        self.hall = create_hall(
            name='Concurrent Hall',
            rows=3,
            seats_per_row=5,
            price_standard=Decimal('250.00'),
            price_vip=Decimal('350.00')
        )

        self.movie = create_movie(
            title='Concurrent Movie',
            description='Description',
            duration=120
        )

        self.screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=(
                timezone.now() + timedelta(days=1)
            )
        )

        self.seat = self.hall.seats.first()

        set_hall_sales(
            self.hall.id,
            True
        )

    def test_concurrent_booking_same_seat(self):
        barrier = Barrier(2)

        screening_id = self.screening.id
        seat_id = self.seat.id

        def book_seat():
            close_old_connections()

            try:
                barrier.wait(timeout=10)

                create_booking(
                    screening_id,
                    [seat_id]
                )

                return 'success'

            except ValidationError:
                return 'rejected'

            finally:
                connections.close_all()

        with ThreadPoolExecutor(
            max_workers=2
        ) as executor:

            first = executor.submit(book_seat)
            second = executor.submit(book_seat)

            results = [
                first.result(timeout=30),
                second.result(timeout=30),
            ]

        self.assertCountEqual(
            results,
            ['success', 'rejected']
        )

        self.assertEqual(
            Booking.objects.count(),
            1
        )

        self.assertEqual(
            Ticket.objects.count(),
            1
        )
