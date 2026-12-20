from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Event, Feedback, Registration, Stage, User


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

    FINISHED_EVENTS = [
        {
            "title": "دورهمی طراحی و خلاقیت",
            "description": "یک دورهمی برای به‌اشتراک‌گذاشتن ایده‌های طراحی و تجربه‌های خلاقانه.",
            "days_ago": 18,
            "category": Event.Category.ART_CULTURE,
            "reviews": [
                (0, 5, "فضای خیلی صمیمی بود و با چند نفر آشنا شدم که علایق مشترکی داشتیم."),
                (1, 4, "برنامه‌ریزی خوبی داشت؛ بخش گفت‌وگوها برایم جذاب‌تر بود."),
                (2, 5, "ایده‌های تازه و کاربردی گرفتم. امیدوارم دوباره برگزار شود!"),
            ],
        },
        {
            "title": "کارگاه ساخت محصول دیجیتال",
            "description": "یک کارگاه عملی از ایده‌پردازی تا طراحی نمونهٔ اولیهٔ محصول.",
            "days_ago": 9,
            "category": Event.Category.TECHNOLOGY,
            "reviews": [
                (1, 5, "مطالب روشن و قابل‌استفاده بودند؛ تمرین گروهی خیلی کمک کرد."),
                (3, 4, "تجربهٔ خوبی بود و از بخش نمونه‌سازی چیزهای زیادی یاد گرفتم."),
                (4, 5, "برگزارکننده به سؤال‌ها با حوصله جواب می‌داد. پیشنهادش می‌کنم."),
            ],
        },
        {
            "title": "صبح پیاده‌روی و عکاسی",
            "description": "گشت‌وگذار کوتاه در شهر برای دیدن جزئیات تازه و ثبت قاب‌های ساده.",
            "days_ago": 4,
            "category": Event.Category.SPORTS,
            "reviews": [
                (0, 5, "صبح پرانرژی و متفاوتی بود؛ مسیر هم برای عکاسی عالی بود."),
                (5, 4, "جمع دوستانه‌ای بود و از نکته‌های عکاسی استفاده کردم."),
            ],
        },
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

        multi_start = start_base + timedelta(days=14)
        multi_event, _ = Event.objects.update_or_create(
            title="Multi-stage Product Design Bootcamp",
            organizer=organizer,
            defaults={
                "description": "A practical three-stage bootcamp from research to a tested prototype.",
                "category": Event.Category.TECHNOLOGY,
                "start_at": multi_start,
                "end_at": multi_start + timedelta(hours=7),
                "capacity": 60,
                "status": Event.Status.PUBLISHED,
            },
        )
        stage_data = [
            (1, "Research and problem framing", "Discover the audience and define the problem.", 0, 2),
            (2, "Idea and interaction design", "Turn findings into a clear product flow.", 2, 4),
            (3, "Prototype review", "Present a prototype and receive practical feedback.", 5, 7),
        ]
        for order, title, description, start_hour, end_hour in stage_data:
            Stage.objects.update_or_create(
                event=multi_event,
                order=order,
                defaults={
                    "title": title,
                    "description": description,
                    "start_at": multi_start + timedelta(hours=start_hour),
                    "end_at": multi_start + timedelta(hours=end_hour),
                    "capacity": 12 + order * 4,
                    "speaker": "Event Planet Team",
                },
            )
        for participant in participants[:4]:
            selected_stage = multi_event.stages.order_by("order").first() if participant == participants[0] else None
            Registration.objects.update_or_create(
                event=multi_event,
                participant=participant,
                stage=selected_stage,
                defaults={
                    "status": Registration.Status.REGISTERED,
                    "scope": Registration.Scope.STAGE if selected_stage else Registration.Scope.EVENT,
                },
            )

        finished_start = start_base - timedelta(days=30)
        for sample in self.FINISHED_EVENTS:
            start_at = finished_start + timedelta(days=sample["days_ago"])
            event, _ = Event.objects.update_or_create(
                title=sample["title"],
                organizer=organizer,
                defaults={
                    "description": sample["description"],
                    "category": sample["category"],
                    "start_at": start_at,
                    "end_at": start_at + timedelta(hours=2),
                    "capacity": 40,
                    "status": Event.Status.FINISHED,
                },
            )
            for participant_index, rating, comment in sample["reviews"]:
                participant = participants[participant_index]
                Registration.objects.get_or_create(
                    event=event,
                    participant=participant,
                    defaults={"status": Registration.Status.REGISTERED},
                )
                Feedback.objects.get_or_create(
                    event=event,
                    participant=participant,
                    defaults={"rating": rating, "comment": comment},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo data ready: {len(self.EVENTS) + 1} published events, {len(self.FINISHED_EVENTS)} finished events "
                f"with sample reviews, and {len(participants)} participants ({created_events} new events)."
            )
        )
