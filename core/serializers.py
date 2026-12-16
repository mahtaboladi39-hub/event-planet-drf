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

    class Meta:
        model = User
        fields = ["id", "email", "password", "name", "role"]

    def validate(self, attrs):
        user = User(email=attrs.get("email", ""), name=attrs.get("name", ""))
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "name", "role"]


class EventSerializer(serializers.ModelSerializer):
    organizer = UserSerializer(read_only=True)
    stages = serializers.SerializerMethodField()
    attributes = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ["id", "title", "description", "start_at", "end_at", "capacity", "organizer", "status", "stages", "attributes", "created_at", "updated_at"]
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
        return attrs


class StageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stage
        fields = ["id", "event", "order", "title", "description", "start_at", "end_at", "speaker", "judge", "coach", "created_at"]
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

    class Meta:
        model = Registration
        fields = ["id", "event", "event_title", "status", "registered_at"]
        read_only_fields = fields


class FeedbackSerializer(serializers.ModelSerializer):
    participant = UserSerializer(read_only=True)

    class Meta:
        model = Feedback
        fields = ["id", "event", "participant", "rating", "comment", "created_at"]
        read_only_fields = ["id", "event", "participant", "created_at"]


class EventResultSerializer(serializers.ModelSerializer):
    participant = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=User.Role.PARTICIPANT))
    participant_name = serializers.CharField(source="participant.name", read_only=True)

    class Meta:
        model = EventResult
        fields = ["id", "participant", "participant_name", "rank", "score", "note", "published_at"]
        read_only_fields = ["id", "published_at"]
