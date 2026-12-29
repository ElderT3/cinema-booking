
import base64
import json
from io import BytesIO

import qrcode


def get_ticket_qr_payload(ticket):
    return {
        'ticket_code': str(ticket.code),
        'screening_id': ticket.screening_id,
        'row': ticket.seat.row,
        'seat': ticket.seat.number,
    }


def generate_ticket_qr(ticket):
    payload = get_ticket_qr_payload(ticket)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4
    )

    qr.add_data(
        json.dumps(
            payload,
            ensure_ascii=False
        )
    )

    qr.make(fit=True)

    image = qr.make_image(
        fill_color='black',
        back_color='white'
    )

    buffer = BytesIO()
    image.save(buffer, format='PNG')

    return buffer.getvalue()


def generate_ticket_qr_base64(ticket):
    qr_image = generate_ticket_qr(ticket)

    encoded_image = base64.b64encode(
        qr_image
    ).decode('ascii')

    return f'data:image/png;base64,{encoded_image}'
