
import base64
import uuid

from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from PIL import Image

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.utils import timezone

from apps.halls.models import Seat
from apps.halls.services import (
    create_hall,
    update_seat,
    update_hall_prices,
    set_hall_sales,
)
from apps.movies.services import (
    create_movie,
    set_movie_active,
)
from apps.screenings.services import (
    create_screening,
    set_screening_active,
)

from .models import Booking, Ticket
from .services import (
    create_booking,
    get_booking_by_code,
    get_ticket_by_code,
    get_booked_seat_ids,
)
from .qr import (
    get_ticket_qr_payload,
    generate_ticket_qr,
    generate_ticket_qr_base64,
)
from .validators import validate_ticket


class BookingTestBase(TestCase):

    def setUp(self):
        self.hall = create_hall(
            name='Test Hall',
            rows=5,
            seats_per_row=8,
            price_standard=Decimal('250.00'),
            price_vip=Decimal('350.00')
        )

        self.movie = create_movie(
            title='Test Movie',
            description='Test description',
            duration=120
        )

        self.start_time = (
            timezone.now() + timedelta(days=1)
        )

        self.screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=self.start_time
        )

        self.standard_seat = self.hall.seats.get(
            row=1,
            number=1
        )

        self.vip_seat = self.hall.seats.get(
            row=1,
            number=2
        )

        self.vip_seat = update_seat(
            self.vip_seat.id,
            seat_type=Seat.SeatType.VIP
        )

        set_hall_sales(self.hall.id, True)

    def book_standard_seat(self):
        return create_booking(
            self.screening.id,
            [self.standard_seat.id]
        )


class BookingServiceTests(BookingTestBase):

    def test_create_booking(self):
        booking = self.book_standard_seat()

        self.assertEqual(
            booking.screening,
            self.screening
        )

        self.assertEqual(
            booking.tickets.count(),
            1
        )

    def test_multiple_seats(self):
        booking = create_booking(
            self.screening.id,
            [
                self.standard_seat.id,
                self.vip_seat.id,
            ]
        )

        self.assertEqual(
            booking.tickets.count(),
            2
        )

    def test_standard_price(self):
        booking = self.book_standard_seat()

        self.assertEqual(
            booking.tickets.first().price,
            Decimal('250.00')
        )

    def test_vip_price(self):
        booking = create_booking(
            self.screening.id,
            [self.vip_seat.id]
        )

        self.assertEqual(
            booking.tickets.first().price,
            Decimal('350.00')
        )

    def test_total_price(self):
        booking = create_booking(
            self.screening.id,
            [
                self.standard_seat.id,
                self.vip_seat.id,
            ]
        )

        self.assertEqual(
            booking.total_price,
            Decimal('600.00')
        )

    def test_price_snapshot(self):
        booking = self.book_standard_seat()

        update_hall_prices(
            self.hall.id,
            Decimal('300.00'),
            Decimal('400.00')
        )

        self.assertEqual(
            booking.total_price,
            Decimal('250.00')
        )

    def test_empty_seats(self):
        with self.assertRaises(ValidationError):
            create_booking(
                self.screening.id,
                []
            )

    def test_duplicate_seats(self):
        with self.assertRaises(ValidationError):
            create_booking(
                self.screening.id,
                [
                    self.standard_seat.id,
                    self.standard_seat.id,
                ]
            )

    def test_double_booking(self):
        self.book_standard_seat()

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

        self.assertEqual(
            Ticket.objects.count(),
            1
        )

    def test_booking_rollback(self):
        self.book_standard_seat()

        with self.assertRaises(ValidationError):
            create_booking(
                self.screening.id,
                [
                    self.standard_seat.id,
                    self.vip_seat.id,
                ]
            )

        self.assertEqual(
            Booking.objects.count(),
            1
        )

        self.assertEqual(
            Ticket.objects.count(),
            1
        )

        self.assertFalse(
            Ticket.objects.filter(
                seat=self.vip_seat
            ).exists()
        )

    def test_closed_sales(self):
        set_hall_sales(self.hall.id, False)

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

    def test_inactive_screening(self):
        set_screening_active(
            self.screening.id,
            False
        )

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

    def test_inactive_movie(self):
        set_movie_active(
            self.movie.id,
            False
        )

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

    def test_inactive_hall(self):
        self.hall.is_active = False
        self.hall.save(
            update_fields=['is_active']
        )

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

    def test_inactive_seat(self):
        set_hall_sales(self.hall.id, False)

        update_seat(
            self.standard_seat.id,
            is_active=False
        )

        set_hall_sales(self.hall.id, True)

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

    def test_seat_from_another_hall(self):
        second_hall = create_hall(
            name='Second Hall',
            rows=5,
            seats_per_row=8
        )

        seat = second_hall.seats.first()

        with self.assertRaises(ValidationError):
            create_booking(
                self.screening.id,
                [seat.id]
            )

    def test_nonexistent_seat(self):
        with self.assertRaises(ValidationError):
            create_booking(
                self.screening.id,
                [-1]
            )

    def test_started_screening(self):
        self.screening.start_time = (
            timezone.now() - timedelta(hours=1)
        )

        self.screening.save(
            update_fields=['start_time']
        )

        with self.assertRaises(ValidationError):
            self.book_standard_seat()

    def test_same_seat_different_screenings(self):
        self.book_standard_seat()

        second_screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=(
                self.start_time + timedelta(hours=3)
            )
        )

        booking = create_booking(
            second_screening.id,
            [self.standard_seat.id]
        )

        self.assertEqual(
            booking.tickets.count(),
            1
        )

        self.assertEqual(
            Ticket.objects.count(),
            2
        )

    def test_get_booking_by_code(self):
        booking = self.book_standard_seat()

        result = get_booking_by_code(
            booking.code
        )

        self.assertEqual(result, booking)

    def test_get_ticket_by_code(self):
        booking = self.book_standard_seat()
        ticket = booking.tickets.first()

        result = get_ticket_by_code(
            ticket.code
        )

        self.assertEqual(result, ticket)

    def test_get_booked_seats(self):
        self.book_standard_seat()

        result = get_booked_seat_ids(
            self.screening.id
        )

        self.assertEqual(
            result,
            [self.standard_seat.id]
        )

    def test_unique_ticket_codes(self):
        booking = create_booking(
            self.screening.id,
            [
                self.standard_seat.id,
                self.vip_seat.id,
            ]
        )

        codes = list(
            booking.tickets.values_list(
                'code',
                flat=True
            )
        )

        self.assertEqual(
            len(set(codes)),
            2
        )

    def test_database_unique_constraint(self):
        booking = self.book_standard_seat()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Ticket.objects.create(
                    booking=booking,
                    screening=self.screening,
                    seat=self.standard_seat,
                    price=Decimal('250.00')
                )

        self.assertEqual(
            Ticket.objects.count(),
            1
        )

    def test_protect_booked_seat(self):
        self.book_standard_seat()

        with self.assertRaises(ProtectedError):
            self.standard_seat.delete()

    def test_protect_booked_screening(self):
        self.book_standard_seat()

        with self.assertRaises(ProtectedError):
            self.screening.delete()


class TicketQRTests(BookingTestBase):

    def setUp(self):
        super().setUp()

        self.booking = self.book_standard_seat()
        self.ticket = self.booking.tickets.first()

    def test_qr_payload(self):
        payload = get_ticket_qr_payload(
            self.ticket
        )

        self.assertEqual(
            payload,
            {
                'ticket_code': str(self.ticket.code),
                'screening_id': self.screening.id,
                'row': self.standard_seat.row,
                'seat': self.standard_seat.number,
            }
        )

    def test_generate_qr_png(self):
        result = generate_ticket_qr(
            self.ticket
        )

        self.assertIsInstance(result, bytes)

        with Image.open(BytesIO(result)) as image:
            self.assertEqual(
                image.format,
                'PNG'
            )

            image.verify()

    def test_generate_qr_base64(self):
        result = generate_ticket_qr_base64(
            self.ticket
        )

        prefix = 'data:image/png;base64,'

        self.assertTrue(
            result.startswith(prefix)
        )

        decoded = base64.b64decode(
            result[len(prefix):],
            validate=True
        )

        with Image.open(BytesIO(decoded)) as image:
            self.assertEqual(
                image.format,
                'PNG'
            )

            image.verify()


class TicketValidationTests(BookingTestBase):

    def setUp(self):
        super().setUp()

        self.booking = self.book_standard_seat()
        self.ticket = self.booking.tickets.first()

    def test_valid_ticket(self):
        result = validate_ticket(
            self.ticket.code,
            self.screening.id
        )

        self.assertEqual(
            result,
            self.ticket
        )

    def test_invalid_ticket_code(self):
        with self.assertRaises(ValidationError):
            validate_ticket(
                'invalid-code',
                self.screening.id
            )

    def test_nonexistent_ticket(self):
        with self.assertRaises(ValidationError):
            validate_ticket(
                uuid.uuid4(),
                self.screening.id
            )

    def test_wrong_screening(self):
        second_screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=(
                self.start_time + timedelta(hours=3)
            )
        )

        with self.assertRaises(ValidationError):
            validate_ticket(
                self.ticket.code,
                second_screening.id
            )

    def test_inactive_screening(self):
        self.screening.is_active = False

        self.screening.save(
            update_fields=['is_active']
        )

        with self.assertRaises(ValidationError):
            validate_ticket(
                self.ticket.code,
                self.screening.id
            )

    def test_finished_screening(self):
        self.screening.start_time = (
            timezone.now() - timedelta(hours=3)
        )

        self.screening.save(
            update_fields=['start_time']
        )

        with self.assertRaises(ValidationError):
            validate_ticket(
                self.ticket.code,
                self.screening.id
            )
