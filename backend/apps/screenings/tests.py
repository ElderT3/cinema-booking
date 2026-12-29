
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.halls.services import create_hall
from apps.movies.services import (
    create_movie,
    set_movie_active,
)

from .models import Screening
from .services import (
    create_screening,
    update_screening,
    delete_screening,
    set_screening_active,
)


class ScreeningServiceTests(TestCase):

    def setUp(self):
        self.hall = create_hall(
            name='Test Hall',
            rows=5,
            seats_per_row=8
        )

        self.movie = create_movie(
            title='Test Movie',
            description='Test description',
            duration=120
        )

        self.start_time = (
            timezone.now() + timedelta(days=1)
        ).replace(
            minute=0,
            second=0,
            microsecond=0
        )

        self.screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=self.start_time
        )

    def test_create_screening(self):
        self.assertEqual(
            self.screening.movie,
            self.movie
        )

        self.assertEqual(
            self.screening.hall,
            self.hall
        )

        self.assertTrue(self.screening.is_active)

    def test_end_time(self):
        self.assertEqual(
            self.screening.end_time,
            self.start_time + timedelta(minutes=120)
        )

    def test_create_screening_in_past(self):
        with self.assertRaises(ValidationError):
            create_screening(
                movie_id=self.movie.id,
                hall_id=self.hall.id,
                start_time=timezone.now() - timedelta(days=1)
            )

    def test_duplicate_start_time(self):
        with self.assertRaises(ValidationError):
            create_screening(
                movie_id=self.movie.id,
                hall_id=self.hall.id,
                start_time=self.start_time
            )

    def test_overlapping_screening_after(self):
        with self.assertRaises(ValidationError):
            create_screening(
                movie_id=self.movie.id,
                hall_id=self.hall.id,
                start_time=self.start_time + timedelta(hours=1)
            )

    def test_overlapping_screening_before(self):
        with self.assertRaises(ValidationError):
            create_screening(
                movie_id=self.movie.id,
                hall_id=self.hall.id,
                start_time=self.start_time - timedelta(hours=1)
            )

    def test_adjacent_screening(self):
        screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=self.screening.end_time
        )

        self.assertIsNotNone(screening.pk)

    def test_same_time_different_halls(self):
        second_hall = create_hall(
            name='Second Hall',
            rows=5,
            seats_per_row=8
        )

        screening = create_screening(
            movie_id=self.movie.id,
            hall_id=second_hall.id,
            start_time=self.start_time
        )

        self.assertEqual(screening.hall, second_hall)

    def test_inactive_movie(self):
        set_movie_active(self.movie.id, False)

        with self.assertRaises(ValidationError):
            create_screening(
                movie_id=self.movie.id,
                hall_id=self.hall.id,
                start_time=self.start_time + timedelta(hours=3)
            )

    def test_inactive_hall(self):
        self.hall.is_active = False
        self.hall.save(update_fields=['is_active'])

        with self.assertRaises(ValidationError):
            create_screening(
                movie_id=self.movie.id,
                hall_id=self.hall.id,
                start_time=self.start_time + timedelta(hours=3)
            )

    def test_update_screening(self):
        new_time = self.start_time + timedelta(hours=3)

        update_screening(
            self.screening.id,
            start_time=new_time
        )

        self.screening.refresh_from_db()

        self.assertEqual(
            self.screening.start_time,
            new_time
        )

    def test_update_screening_overlap(self):
        second_screening = create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=self.start_time + timedelta(hours=3)
        )

        with self.assertRaises(ValidationError):
            update_screening(
                second_screening.id,
                start_time=self.start_time + timedelta(hours=1)
            )

        second_screening.refresh_from_db()

        self.assertEqual(
            second_screening.start_time,
            self.start_time + timedelta(hours=3)
        )

    def test_update_invalid_field(self):
        with self.assertRaises(ValidationError):
            update_screening(
                self.screening.id,
                id=999
            )

    def test_delete_screening(self):
        screening_id = self.screening.id

        delete_screening(screening_id)

        self.assertFalse(
            Screening.objects.filter(
                pk=screening_id
            ).exists()
        )

    def test_deactivate_screening(self):
        set_screening_active(
            self.screening.id,
            False
        )

        self.screening.refresh_from_db()

        self.assertFalse(self.screening.is_active)

    def test_activate_screening(self):
        set_screening_active(
            self.screening.id,
            False
        )

        set_screening_active(
            self.screening.id,
            True
        )

        self.screening.refresh_from_db()

        self.assertTrue(self.screening.is_active)

    def test_activate_overlapping_screening(self):
        set_screening_active(
            self.screening.id,
            False
        )

        create_screening(
            movie_id=self.movie.id,
            hall_id=self.hall.id,
            start_time=self.start_time + timedelta(hours=1)
        )

        with self.assertRaises(ValidationError):
            set_screening_active(
                self.screening.id,
                True
            )

        self.screening.refresh_from_db()

        self.assertFalse(self.screening.is_active)

    def test_update_started_screening(self):
        self.screening.start_time = (
            timezone.now() - timedelta(hours=1)
        )

        self.screening.save(
            update_fields=['start_time']
        )

        with self.assertRaises(ValidationError):
            update_screening(
                self.screening.id,
                start_time=self.start_time
            )

    def test_delete_started_screening(self):
        self.screening.start_time = (
            timezone.now() - timedelta(hours=1)
        )

        self.screening.save(
            update_fields=['start_time']
        )

        with self.assertRaises(ValidationError):
            delete_screening(self.screening.id)
