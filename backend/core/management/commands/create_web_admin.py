import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from core.models import CustomUser


class Command(BaseCommand):
    help = "Interactively create a website administrator without developer superuser access."

    def handle(self, *args, **options):
        try:
            email = input("Email: ").strip()
            username = input("Username: ").strip()
            password = getpass.getpass("Password: ")
            confirmation = getpass.getpass("Password (again): ")
        except (EOFError, KeyboardInterrupt) as exc:
            raise CommandError("Administrator creation cancelled.") from exc

        if password != confirmation:
            raise CommandError("Passwords do not match.")
        if not email or not username:
            raise CommandError("Email and username are required.")

        user = CustomUser(
            email=CustomUser.objects.normalize_email(email),
            username=username,
            role=CustomUser.Role.ADMIN,
            is_staff=True,
            is_superuser=False,
        )
        try:
            user.full_clean(exclude=["password"])
            validate_password(password, user=user)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc

        user.set_password(password)
        try:
            with transaction.atomic():
                user.save()
        except IntegrityError as exc:
            raise CommandError("An account with that email or username already exists.") from exc
        self.stdout.write(self.style.SUCCESS("Website administrator created. Sign in at /control/login."))
