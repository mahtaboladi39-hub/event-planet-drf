from django.utils.text import slugify
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Attribute, Event, EventAttributeValue, EventResult, Feedback, Registration, Stage, User


class AttributeValueField(serializers.Field):
    """Accept one scalar value; its allowed type is checked against Attribute."""

    def to_internal_value(self, data):
        return data


class SignupSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=User.Role.choices, required=False, default=User.Role.PARTICIPANT)

    class Meta:
        model = User
        fields = ["id", "email", "password", "name", "role"]

    def validate(self, attrs):
        if "is_organizer" in self.initial_data or "is_staff" in self.initial_data or "is_superuser" in self.initial_data:
            raise serializers.ValidationError({"role": "Account permissions cannot be set through public signup."})
        email = attrs.get("email", "")
        role = attrs.get("role", User.Role.PARTICIPANT)
        if User.objects.filter(email__iexact=email, role=role).exists():
            raise serializers.ValidationError({"email": "An account with this email and account type already exists."})

        user = User(email=email, name=attrs.get("name", ""), role=role)
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        role = validated_data.pop("role", User.Role.PARTICIPANT)
        return User.objects.create_user(password=password, role=role, is_organizer=False, **validated_data)


class RoleLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    username = serializers.EmailField(required=False, write_only=True)
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)

    def validate(self, attrs):
        email = attrs.get("email") or attrs.get("username")
        if not email:
            raise serializers.ValidationError({"email": "This field is required."})
        if attrs.get("email") and attrs.get("username") and attrs["email"].lower() != attrs["username"].lower():
            raise serializers.ValidationError({"email": "Provide one email address."})

        users = User.objects.filter(email__iexact=email)
        role = attrs.get("role")
        if role:
            users = users.filter(role=role)
        elif users.values("role").distinct().count() > 1:
            raise serializers.ValidationError({"role": "Choose whether to sign in as a participant or organizer."})

        password = attrs["password"]
        user = next((candidate for candidate in users if candidate.check_password(password) and candidate.is_active), None)
        if user is None:
            raise serializers.ValidationError({"detail": "Invalid email, account type, or password."})
        attrs["user"] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "name", "role", "is_organizer"]


class PublicOrganizerSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "name"]


class FeedbackParticipantSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "name"]


class EventSerializer(serializers.ModelSerializer):
    organizer = PublicOrganizerSerializer(read_only=True)
    stages = serializers.SerializerMethodField()
    attributes = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ["id", "title", "description", "category", "start_at", "end_at", "capacity", "organizer", "status", "stages", "attributes", "created_at", "updated_at"]
        read_only_fields = ["id", "organizer", "status", "created_at", "updated_at"]

    def get_stages(self, event):
        return StageSerializer(event.stages.all(), many=True).data

    def get_attributes(self, event):
        return EventAttributeValueSerializer(event.attribute_values.select_related("attribute"), many=True).data

    def validate(self, attrs):
        start_at = attrs.get("start_at", getattr(self.instance, "start_at", None))
        end_at = attrs.get("end_at", getattr(self.instance, "end_at", None))
        if start_at and end_at and end_at <= start_at:
            raise serializers.ValidationError({"end_at": "End time must be after start time."})
        if self.instance:
            if self.instance.status != Event.Status.DRAFT:
                for field in ("start_at", "end_at"):
                    if field in attrs and attrs[field] != getattr(self.instance, field):
                        raise serializers.ValidationError({field: "Event times cannot be changed after publishing."})
            capacity = attrs.get("capacity", self.instance.capacity)
            active_count = self.instance.registrations.filter(
                status=Registration.Status.REGISTERED
            ).count()
            if capacity < active_count:
                raise serializers.ValidationError({"capacity": "Capacity cannot be lower than active registrations."})
            if self.instance.stages.exclude(start_at__gte=start_at, end_at__lte=end_at).exists():
                raise serializers.ValidationError("Event times must contain every existing stage.")
        return attrs


class StageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stage
        fields = ["id", "event", "order", "title", "description", "start_at", "end_at", "capacity", "speaker", "judge", "coach", "created_at"]
        read_only_fields = ["id", "event", "created_at"]

    def validate(self, attrs):
        start_at = attrs.get("start_at", getattr(self.instance, "start_at", None))
        end_at = attrs.get("end_at", getattr(self.instance, "end_at", None))
        if start_at and end_at and end_at <= start_at:
            raise serializers.ValidationError({"end_at": "End time must be after start time."})
        event = self.context.get("event", getattr(self.instance, "event", None))
        if event and start_at and end_at and (start_at < event.start_at or end_at > event.end_at):
            raise serializers.ValidationError("Stage dates must fall within the event dates.")
        return attrs


class AttributeSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False, allow_blank=True)

    class Meta:
        model = Attribute
        fields = ["id", "name", "slug", "value_type", "description"]
        read_only_fields = ["id"]

    def create(self, validated_data):
        validated_data["slug"] = validated_data.get("slug") or slugify(validated_data["name"], allow_unicode=True)
        return super().create(validated_data)


class EventAttributeValueSerializer(serializers.ModelSerializer):
    attribute = serializers.PrimaryKeyRelatedField(queryset=Attribute.objects.all())
    value = AttributeValueField(write_only=True)
    attribute_name = serializers.CharField(source="attribute.name", read_only=True)
    value_type = serializers.CharField(source="attribute.value_type", read_only=True)

    class Meta:
        model = EventAttributeValue
        fields = ["id", "attribute", "attribute_name", "value_type", "value"]
        read_only_fields = ["id", "attribute_name", "value_type"]

    def validate(self, attrs):
        attribute = attrs.get("attribute", getattr(self.instance, "attribute", None))
        if "value" not in attrs and self.instance:
            field_for_type = {
                Attribute.ValueType.STRING: "value_str",
                Attribute.ValueType.INTEGER: "value_int",
                Attribute.ValueType.BOOLEAN: "value_bool",
                Attribute.ValueType.DATE: "value_date",
            }
            old_field = field_for_type[self.instance.attribute.value_type]
            value = getattr(self.instance, old_field)
            if attribute.value_type != self.instance.attribute.value_type:
                raise serializers.ValidationError({"value": "Provide a value matching the new attribute type."})
            attrs["_typed_value"] = (old_field, value)
            return attrs
        value = attrs.get("value")
        expected = {
            Attribute.ValueType.STRING: (str, "value_str"),
            Attribute.ValueType.INTEGER: (int, "value_int"),
            Attribute.ValueType.BOOLEAN: (bool, "value_bool"),
            Attribute.ValueType.DATE: (str, "value_date"),
        }
        python_type, field = expected[attribute.value_type]
        if attribute.value_type == Attribute.ValueType.INTEGER and isinstance(value, bool):
            raise serializers.ValidationError({"value": "Provide an integer value."})
        if not isinstance(value, python_type):
            raise serializers.ValidationError({"value": f"Value must match the {attribute.value_type.lower()} type."})
        try:
            if field == "value_date":
                value = serializers.DateField().to_internal_value(value)
        except serializers.ValidationError:
            raise serializers.ValidationError({"value": "Use a valid date such as 2026-12-31."})
        attrs["attribute"] = attribute
        attrs["_typed_value"] = (field, value)
        return attrs

    def create(self, validated_data):
        field, value = validated_data.pop("_typed_value")
        validated_data.pop("value", None)
        instance = EventAttributeValue(**validated_data)
        setattr(instance, field, value)
        instance.full_clean()
        instance.save()
        return instance

    def update(self, instance, validated_data):
        field, value = validated_data.pop("_typed_value")
        validated_data.pop("value", None)
        instance.attribute = validated_data.get("attribute", instance.attribute)
        for name in ["value_str", "value_int", "value_bool", "value_date"]:
            setattr(instance, name, value if name == field else None)
        instance.full_clean()
        instance.save()
        return instance

    def to_representation(self, instance):
        data = super().to_representation(instance)
        value_by_type = {
            Attribute.ValueType.STRING: instance.value_str,
            Attribute.ValueType.INTEGER: instance.value_int,
            Attribute.ValueType.BOOLEAN: instance.value_bool,
            Attribute.ValueType.DATE: instance.value_date,
        }
        data["value"] = value_by_type[instance.attribute.value_type]
        return data


class RegistrationSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    event_description = serializers.CharField(source="event.description", read_only=True)
    event_start_at = serializers.DateTimeField(source="event.start_at", read_only=True)
    event_end_at = serializers.DateTimeField(source="event.end_at", read_only=True)
    event_capacity = serializers.IntegerField(source="event.capacity", read_only=True)
    stage_title = serializers.CharField(source="stage.title", read_only=True, allow_null=True)
    stage_capacity = serializers.IntegerField(source="stage.capacity", read_only=True, allow_null=True)
    event_status = serializers.CharField(source="event.status", read_only=True)
    organizer_name = serializers.CharField(source="event.organizer.name", read_only=True)

    class Meta:
        model = Registration
        fields = ["id", "event", "stage", "stage_title", "stage_capacity", "event_title", "event_description", "event_start_at", "event_end_at", "event_capacity", "event_status", "organizer_name", "status", "scope", "registered_at"]
        read_only_fields = fields


class FeedbackSerializer(serializers.ModelSerializer):
    participant = FeedbackParticipantSerializer(read_only=True)

    class Meta:
        model = Feedback
        fields = ["id", "event", "participant", "rating", "comment", "created_at"]
        read_only_fields = ["id", "event", "participant", "created_at"]


class PublicFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feedback
        fields = ["rating", "comment", "created_at"]
        read_only_fields = fields


class EventResultSerializer(serializers.ModelSerializer):
    participant = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=User.Role.PARTICIPANT))
    participant_name = serializers.CharField(source="participant.name", read_only=True)

    class Meta:
        model = EventResult
        fields = ["id", "participant", "participant_name", "rank", "score", "note", "published_at"]
        read_only_fields = ["id", "published_at"]
