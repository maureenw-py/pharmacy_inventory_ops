from django.core.mail import EmailMessage
from django.conf import settings
from django.template.loader import render_to_string


class Util:
    @staticmethod
    def send_email(subject, content, to_email):
        email = EmailMessage(
            subject=subject,
            body=content,
            from_email="default@from.com",
            to=[to_email],
        )
        return email.send()