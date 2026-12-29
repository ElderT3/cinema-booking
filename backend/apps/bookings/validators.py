
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Ticket


def validate_ticket(ticket_code, screening_id):
    try:
        ticket_code = UUID(str(ticket_code))
    except (ValueError, TypeError):
        raise ValidationError(
            'Некорректный код билета.'
        )

    try:
        ticket = Ticket.objects.select_related(
            'booking',
            'screening',
            'screening__movie',
            'screening__hall',
            'seat'
        ).get(code=ticket_code)

    except Ticket.DoesNotExist:
        raise ValidationError(
            'Билет не найден.'
        )

    if ticket.screening_id != screening_id:
        raise ValidationError(
            'Билет оформлен на другой киносеанс.'
        )

    if not ticket.screening.is_active:
        raise ValidationError(
            'Киносеанс неактивен.'
        )

    if timezone.now() >= ticket.screening.end_time:
        raise ValidationError(
            'Киносеанс уже завершён.'
        )

    return ticket
