from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Event, Registration, User


class Command(BaseCommand):
    help = "Add sample events and registrations for a local Event Planet demo."

    EVENTS = [
        ("صبحانه و ایده‌های بزرگ", "یک دورهمی دوستانه برای گفت‌وگو درباره ایده‌های تازه، کارآفرینی و شروع کسب‌وکار.", 3, 45, Event.Category.BUSINESS),
        ("کارگاه عکاسی خیابانی", "قدم‌زدن در شهر، یادگیری ترکیب‌بندی و ثبت لحظه‌های روزمره با دوربین یا موبایل.", 7, 24, Event.Category.ART_CULTURE),
        ("شب موسیقی آکوستیک", "یک شب صمیمی با اجرای زنده موسیقی و فرصت آشنایی با هنرمندان محلی.", 12, 80, Event.Category.ART_CULTURE),
        ("آشنایی با هوش مصنوعی", "کارگاهی مقدماتی و کاربردی برای شناخت ابزارهای هوش مصنوعی و استفاده از آن‌ها در کارهای روزانه.", 18, 35, Event.Category.TECHNOLOGY),
        ("باشگاه کتاب؛ انسان در جست‌وجوی معنا", "گفت‌وگویی آزاد درباره کتاب، تجربه‌های شخصی و پیدا کردن نگاه‌های تازه.", 25, 30, Event.Category.ART_CULTURE),
        ("طراحی تجربه کاربری از صفر", "یک جلسه عملی برای آشنایی با تحقیق کاربر، طراحی مسیر و ساخت نمونه اولیه.", 33, 40, Event.Category.TECHNOLOGY),
        ("پیاده‌روی و عکاسی در طبیعت", "یک برنامه سبک برای گشت‌وگذار در طبیعت، عکاسی و آشنایی با آدم‌های تازه.", 42, 28, Event.Category.SPORTS),
        ("بازارچه هنرهای دست‌ساز", "بازارچه‌ای کوچک برای دیدن و خرید آثار هنرمندان و سازندگان محلی.", 55, 100, Event.Category.ART_CULTURE),
    ]

    PARTICIPANTS = [
        ("sara.demo@example.com", "سارا احمدی"),
        ("amir.demo@example.com", "امیر رضایی"),
        ("nilo.demo@example.com", "نیلوفر کریمی"),
        ("armin.demo@example.com", "آرمین محمدی"),
        ("tara.demo@example.com", "تارا حسینی"),
        ("danial.demo@example.com", "دانیال مرادی"),
    ]

    def handle(self, *args, **options):
        organizer, created = User.objects.get_or_create(
            email="demo.organizer@example.com",
            defaults={"name": "تیم ایونت پلنت", "role": User.Role.ORGANIZER},
        )
        if created:
            organizer.set_unusable_password()
            organizer.save(update_fields=["password"])

        participants = []
        for email, name in self.PARTICIPANTS:
            participant, created = User.objects.get_or_create(
                email=email,
                defaults={"name": name, "role": User.Role.PARTICIPANT},
            )
            if created:
                participant.set_unusable_password()
                participant.save(update_fields=["password"])
            participants.append(participant)

        start_base = timezone.now().replace(minute=0, second=0, microsecond=0)
        created_events = 0
        for index, (title, description, days_ahead, capacity, category) in enumerate(self.EVENTS):
            start_at = start_base + timedelta(days=days_ahead)
            event, created = Event.objects.update_or_create(
                title=title,
                organizer=organizer,
                defaults={
                    "description": description,
                    "category": category,
                    "start_at": start_at,
                    "end_at": start_at + timedelta(hours=2),
                    "capacity": capacity,
                    "status": Event.Status.PUBLISHED,
                },
            )
            created_events += int(created)
            for participant in participants[: 2 + index % 4]:
                Registration.objects.get_or_create(
                    event=event,
                    participant=participant,
                    defaults={"status": Registration.Status.REGISTERED},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo data ready: {len(self.EVENTS)} published events and {len(participants)} sample participants "
                f"({created_events} new events)."
            )
        )
