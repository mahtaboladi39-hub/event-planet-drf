from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email).strip().lower()
        role = extra_fields.get("role", User.Role.PARTICIPANT)
        if self.filter(email__iexact=email, role=role).exists():
            raise ValueError("An account with this email and role already exists.")
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def get_by_natural_key(self, email):
        user = self.filter(email__iexact=email, is_staff=True).first()
        if user is None:
            user = self.filter(email__iexact=email, role=User.Role.ORGANIZER).first()
        if user is None:
            raise self.model.DoesNotExist
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["role"] = User.Role.ORGANIZER
        extra_fields["is_organizer"] = True
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        PARTICIPANT = "PARTICIPANT", "Participant"
        ORGANIZER = "ORGANIZER", "Organizer"

    username = None
    email = models.EmailField()
    name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PARTICIPANT)
    is_organizer = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["email", "role"], name="unique_user_email_per_role")
        ]

    @property
    def can_organize_events(self):
        return self.is_organizer or self.role == self.Role.ORGANIZER

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def clean(self):
        super().clean()
        if self._state.adding and self.email and type(self).objects.filter(
            email__iexact=self.email, role=self.role
        ).exists():
            raise ValidationError({"email": "An account with this email and role already exists."})

    def save(self, *args, **kwargs):
        if self._state.adding and self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"


class Event(models.Model):
    class Category(models.TextChoices):
        EDUCATION = "EDUCATION", "آموزش و کارگاه"
        TECHNOLOGY = "TECHNOLOGY", "فناوری و خلاقیت"
        ART_CULTURE = "ART_CULTURE", "هنر و فرهنگ"
        SPORTS = "SPORTS", "ورزش و سلامت"
        BUSINESS = "BUSINESS", "کسب‌وکار و شبکه‌سازی"
        ENTERTAINMENT = "ENTERTAINMENT", "سرگرمی و دورهمی"
        OTHER = "OTHER", "سایر"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        CLOSED = "CLOSED", "Closed"
        FINISHED = "FINISHED", "Finished"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(capacity__gte=1), name="event_capacity_min_1")]

    def clean(self):
        if self.end_at and self.start_at and self.end_at <= self.start_at:
            raise ValidationError({"end_at": "End time must be after start time."})

    def transition_to(self, new_status):
        allowed = {
            self.Status.DRAFT: self.Status.PUBLISHED,
            self.Status.PUBLISHED: self.Status.CLOSED,
            self.Status.CLOSED: self.Status.FINISHED,
        }
        if allowed.get(self.status) != new_status:
            raise ValidationError("This event status change is not allowed.")
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])

    def __str__(self):
        return self.title


class Stage(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="stages")
    order = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    speaker = models.CharField(max_length=150, blank=True)
    judge = models.CharField(max_length=150, blank=True)
    coach = models.CharField(max_length=150, blank=True)
    capacity = models.PositiveIntegerField(default=30, validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(fields=["event", "order"], name="unique_stage_order_per_event"),
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="stage_capacity_min_1"),
        ]

    def clean(self):
        if self.end_at and self.start_at and self.end_at <= self.start_at:
            raise ValidationError({"end_at": "End time must be after start time."})
        if self.event_id and self.start_at and self.end_at:
            if self.start_at < self.event.start_at or self.end_at > self.event.end_at:
                raise ValidationError("Stage dates must fall within the event dates.")


class Attribute(models.Model):
    class ValueType(models.TextChoices):
        STRING = "STRING", "String"
        INTEGER = "INTEGER", "Integer"
        BOOLEAN = "BOOLEAN", "Boolean"
        DATE = "DATE", "Date"

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True)
    value_type = models.CharField(max_length=10, choices=ValueType.choices)
    description = models.CharField(max_length=250, blank=True)

    def clean(self):
        if not self.pk:
            return
        old_type = type(self).objects.filter(pk=self.pk).values_list("value_type", flat=True).first()
        if old_type and old_type != self.value_type and self.event_values.exists():
            raise ValidationError({"value_type": "An attribute type cannot change while events use it."})

    def __str__(self):
        return self.name


class EventAttributeValue(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="attribute_values")
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE, related_name="event_values")
    value_str = models.TextField(null=True, blank=True)
    value_int = models.IntegerField(null=True, blank=True)
    value_bool = models.BooleanField(null=True, blank=True)
    value_date = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "attribute"], name="unique_attribute_per_event"),
            models.CheckConstraint(
                condition=(
                    models.Q(value_str__isnull=False, value_int__isnull=True, value_bool__isnull=True, value_date__isnull=True)
                    | models.Q(value_str__isnull=True, value_int__isnull=False, value_bool__isnull=True, value_date__isnull=True)
                    | models.Q(value_str__isnull=True, value_int__isnull=True, value_bool__isnull=False, value_date__isnull=True)
                    | models.Q(value_str__isnull=True, value_int__isnull=True, value_bool__isnull=True, value_date__isnull=False)
                ),
                name="event_attr_exactly_one_value",
            ),
        ]

    def clean(self):
        values = {
            Attribute.ValueType.STRING: self.value_str,
            Attribute.ValueType.INTEGER: self.value_int,
            Attribute.ValueType.BOOLEAN: self.value_bool,
            Attribute.ValueType.DATE: self.value_date,
        }
        present = [kind for kind, value in values.items() if value is not None]
        if present != [self.attribute.value_type]:
            raise ValidationError("Set exactly one value matching the attribute type.")


class Registration(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        CANCELLED = "CANCELLED", "Cancelled"

    class Scope(models.TextChoices):
        EVENT = "EVENT", "Whole event"
        STAGE = "STAGE", "Specific stage"
        FIRST_STAGE = "FIRST_STAGE", "First stage only"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    participant = models.ForeignKey(User, on_delete=models.CASCADE, related_name="registrations")
    stage = models.ForeignKey(Stage, on_delete=models.CASCADE, related_name="registrations", null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTERED)
    scope = models.CharField(max_length=12, choices=Scope.choices, default=Scope.EVENT)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["event", "participant", "stage"], name="unique_registration_per_stage"),
            models.UniqueConstraint(fields=["event", "participant"], condition=models.Q(stage__isnull=True), name="unique_event_registration"),
        ]


class Feedback(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="feedback")
    participant = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedback")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "participant"], name="unique_feedback_per_event")]

    def clean(self):
        if self.rating > 5:
            raise ValidationError({"rating": "Rating must be between 1 and 5."})


class EventResult(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="results")
    participant = models.ForeignKey(User, on_delete=models.CASCADE, related_name="event_results")
    rank = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    score = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    note = models.TextField(blank=True)
    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "participant"], name="unique_result_per_participant")]
