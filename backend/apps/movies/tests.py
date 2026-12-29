
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.halls.services import create_hall
from apps.screenings.services import create_screening

from .models import Movie
from .services import (
    create_movie,
    update_movie,
    delete_movie,
    set_movie_active,
)


class MovieServiceTests(TestCase):

    def setUp(self):
        self.movie = create_movie(
            title='Test Movie',
            description='Test description',
            duration=120,
            country='Russia'
        )

    def create_test_screening(self):
        hall = create_hall(
            name='Test Hall',
            rows=5,
            seats_per_row=8
        )

        return create_screening(
            movie_id=self.movie.id,
            hall_id=hall.id,
            start_time=timezone.now() + timedelta(days=1)
        )

    def test_create_movie(self):
        self.assertEqual(self.movie.title, 'Test Movie')
        self.assertEqual(self.movie.duration, 120)
        self.assertTrue(self.movie.is_active)

    def test_empty_title(self):
        with self.assertRaises(ValidationError):
            create_movie(
                title='',
                description='Description',
                duration=120
            )

    def test_invalid_duration(self):
        with self.assertRaises(ValidationError):
            create_movie(
                title='Invalid Movie',
                description='Description',
                duration=0
            )

    def test_maximum_duration(self):
        with self.assertRaises(ValidationError):
            create_movie(
                title='Long Movie',
                description='Description',
                duration=601
            )

    def test_update_movie(self):
        update_movie(
            self.movie.id,
            title='Updated Movie',
            duration=150
        )

        self.movie.refresh_from_db()

        self.assertEqual(self.movie.title, 'Updated Movie')
        self.assertEqual(self.movie.duration, 150)

    def test_update_invalid_field(self):
        with self.assertRaises(ValidationError):
            update_movie(self.movie.id, id=999)

    def test_delete_movie(self):
        movie_id = self.movie.id

        delete_movie(movie_id)

        self.assertFalse(
            Movie.objects.filter(pk=movie_id).exists()
        )

    def test_deactivate_movie(self):
        set_movie_active(self.movie.id, False)

        self.movie.refresh_from_db()

        self.assertFalse(self.movie.is_active)

    def test_activate_movie(self):
        set_movie_active(self.movie.id, False)
        set_movie_active(self.movie.id, True)

        self.movie.refresh_from_db()

        self.assertTrue(self.movie.is_active)

    def test_delete_movie_with_screenings(self):
        self.create_test_screening()

        with self.assertRaises(ValidationError):
            delete_movie(self.movie.id)

        self.assertTrue(
            Movie.objects.filter(pk=self.movie.id).exists()
        )

    def test_change_duration_with_screenings(self):
        self.create_test_screening()

        with self.assertRaises(ValidationError):
            update_movie(self.movie.id, duration=180)

        self.movie.refresh_from_db()

        self.assertEqual(self.movie.duration, 120)

    def test_update_title_with_screenings(self):
        self.create_test_screening()

        update_movie(
            self.movie.id,
            title='New Movie Title'
        )

        self.movie.refresh_from_db()

        self.assertEqual(
            self.movie.title,
            'New Movie Title'
        )
