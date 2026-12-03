"""Geographic reference data and auditable source-release records."""

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models, router, transaction
from django.db.models import Q


def validate_source_counts(value):
    """Require a JSON object of non-negative integer counts."""
    if not isinstance(value, dict):
        raise ValidationError("Source counts must be a JSON object.")
    for key, count in value.items():
        if not isinstance(key, str) or not key:
            raise ValidationError("Source count keys must be non-empty strings.")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValidationError("Source counts must be non-negative integers.")


def validate_json_object(value):
    """Require structured metadata to be represented by a JSON object."""
    if not isinstance(value, dict):
        raise ValidationError("This value must be a JSON object.")


class Province(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class City(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255)
    province = models.ForeignKey(
        Province,
        on_delete=models.PROTECT,
        related_name="cities",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("province", "name"),
                name="loc_city_province_name_uniq",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.province})"


class GeographicDataReleaseQuerySet(models.QuerySet):
    """Prevent bulk updates from bypassing the release lifecycle guard."""

    def update(self, **kwargs):
        if {"lifecycle_state", "validation_state"}.intersection(kwargs):
            raise ValidationError(
                "Change release states through GeographicDataRelease model methods."
            )
        return super().update(**kwargs)

    def bulk_update(self, objs, fields, batch_size=None):
        fields = tuple(fields)
        protected_fields = {"lifecycle_state", "validation_state"}
        requested_fields = {getattr(field, "name", field) for field in fields}
        if protected_fields.intersection(requested_fields):
            raise ValidationError(
                "Change release states through GeographicDataRelease model methods."
            )
        return super().bulk_update(objs, fields, batch_size=batch_size)

    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        if any(
            obj.lifecycle_state != GeographicDataRelease.LifecycleState.DRAFT
            for obj in objs
        ):
            raise ValidationError("A new release must start in draft.")
        for obj in objs:
            obj.full_clean()
        return super().bulk_create(objs, **kwargs)


class GeographicDataReleaseManager(
    models.Manager.from_queryset(GeographicDataReleaseQuerySet)
):
    pass


class GeographicDataRelease(models.Model):
    class ValidationState(models.TextChoices):
        PENDING = "pending", "Pending"
        PASSED = "passed", "Passed"
        FAILED = "failed", "Failed"

    class LifecycleState(models.TextChoices):
        DRAFT = "draft", "Draft"
        VALIDATED = "validated", "Validated"
        APPROVED = "approved", "Approved"
        APPLIED = "applied", "Applied"

    _ALLOWED_TRANSITIONS = {
        LifecycleState.DRAFT: frozenset({LifecycleState.VALIDATED}),
        LifecycleState.VALIDATED: frozenset({LifecycleState.APPROVED}),
        LifecycleState.APPROVED: frozenset({LifecycleState.APPLIED}),
        LifecycleState.APPLIED: frozenset(),
    }

    id = models.BigAutoField(primary_key=True)
    source_url = models.URLField(max_length=2000)
    release_year = models.PositiveSmallIntegerField()
    retrieval_date = models.DateField()
    sha256 = models.CharField(
        max_length=64,
        validators=[RegexValidator(r"\A[0-9a-f]{64}\Z")],
    )
    source_counts = models.JSONField(default=dict, validators=[validate_source_counts])
    transformation_details = models.JSONField(
        default=dict,
        validators=[validate_json_object],
    )
    attribution = models.TextField()
    validation_state = models.CharField(
        max_length=8,
        choices=ValidationState.choices,
        default=ValidationState.PENDING,
    )
    lifecycle_state = models.CharField(
        max_length=9,
        choices=LifecycleState.choices,
        default=LifecycleState.DRAFT,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = GeographicDataReleaseManager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(release_year__gt=0),
                name="loc_release_year_positive",
            ),
            models.CheckConstraint(
                condition=Q(sha256__regex=r"\A[0-9a-f]{64}\Z"),
                name="loc_release_sha256_valid",
            ),
            models.CheckConstraint(
                condition=Q(
                    lifecycle_state__in=("draft", "validated", "approved", "applied")
                ),
                name="loc_release_state_valid",
            ),
            models.CheckConstraint(
                condition=Q(validation_state__in=("pending", "passed", "failed")),
                name="loc_release_validation_valid",
            ),
            models.UniqueConstraint(
                fields=("release_year", "sha256"),
                name="loc_release_year_sha_uniq",
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.lifecycle_state != self.LifecycleState.DRAFT
            and self.validation_state != self.ValidationState.PASSED
        ):
            raise ValidationError(
                {"validation_state": "A release must pass validation before advancing."}
            )

    def _check_transition(self, previous_state):
        if previous_state is None:
            if self.lifecycle_state != self.LifecycleState.DRAFT:
                raise ValidationError(
                    {"lifecycle_state": "A new release must start in draft."}
                )
        elif self.lifecycle_state != previous_state:
            allowed = self._ALLOWED_TRANSITIONS[previous_state]
            if self.lifecycle_state not in allowed:
                raise ValidationError(
                    {"lifecycle_state": "This release lifecycle transition is not allowed."}
                )

    def save(self, *args, **kwargs):
        original_lifecycle_state = self.lifecycle_state
        original_validation_state = self.validation_state
        original_updated_at = self.updated_at
        using = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        persisted_states = None
        try:
            with transaction.atomic(using=using):
                if self._state.adding:
                    self._check_transition(None)
                else:
                    persisted_states = (
                        type(self).objects.using(using)
                        .select_for_update()
                        .filter(pk=self.pk)
                        .values("lifecycle_state", "validation_state")
                        .first()
                    )
                    if persisted_states is None:
                        raise ValidationError(
                            "This geographic data release no longer exists."
                        )

                    update_fields = kwargs.get("update_fields")
                    if update_fields is not None:
                        update_fields = tuple(update_fields)
                        kwargs["update_fields"] = update_fields
                        update_field_names = {
                            getattr(field, "name", field) for field in update_fields
                        }
                        if "lifecycle_state" not in update_field_names:
                            self.lifecycle_state = persisted_states["lifecycle_state"]
                        if "validation_state" not in update_field_names:
                            self.validation_state = persisted_states["validation_state"]

                    lifecycle_changed = (
                        self.lifecycle_state != persisted_states["lifecycle_state"]
                    )
                    if lifecycle_changed:
                        self._check_transition(persisted_states["lifecycle_state"])
                        if (
                            persisted_states["validation_state"]
                            != self.ValidationState.PASSED
                        ):
                            raise ValidationError(
                                {
                                    "validation_state": (
                                        "A release must pass validation before advancing."
                                    )
                                }
                            )
                        # The persisted state is authoritative; a stale in-memory
                        # value must not block or authorize this transition.
                        if (
                            update_fields is None
                            or "validation_state" not in update_field_names
                        ):
                            self.validation_state = persisted_states["validation_state"]

                self.full_clean()
                result = super().save(*args, **kwargs)
            return result
        except Exception:
            if persisted_states is None:
                self.lifecycle_state = original_lifecycle_state
                self.validation_state = original_validation_state
            else:
                self.lifecycle_state = persisted_states["lifecycle_state"]
                self.validation_state = persisted_states["validation_state"]
            self.updated_at = original_updated_at
            raise

    def transition_to(self, target_state):
        """Lock, re-read, and persist one forward lifecycle transition."""
        if self._state.adding or self.pk is None:
            raise ValidationError("Save the release in draft before transitioning it.")

        using = router.db_for_write(type(self), instance=self)
        with transaction.atomic(using=using):
            persisted = (
                type(self).objects.using(using)
                .select_for_update()
                .filter(pk=self.pk)
                .first()
            )
            if persisted is None:
                raise ValidationError("This geographic data release no longer exists.")

            allowed = self._ALLOWED_TRANSITIONS[persisted.lifecycle_state]
            if target_state not in allowed:
                raise ValidationError(
                    {"lifecycle_state": "This release lifecycle transition is not allowed."}
                )
            if (
                target_state == self.LifecycleState.VALIDATED
                and persisted.validation_state != self.ValidationState.PASSED
            ):
                raise ValidationError(
                    {"validation_state": "A release must pass validation before advancing."}
                )

            persisted.lifecycle_state = target_state
            persisted.save(update_fields=("lifecycle_state", "updated_at"))
            committed_state = persisted.lifecycle_state
            committed_validation_state = persisted.validation_state
            committed_updated_at = persisted.updated_at

        self.lifecycle_state = committed_state
        self.validation_state = committed_validation_state
        self.updated_at = committed_updated_at

    def __str__(self):
        return f"{self.source_url} ({self.release_year})"


class ProvinceSourceRecord(models.Model):
    id = models.BigAutoField(primary_key=True)
    release = models.ForeignKey(
        GeographicDataRelease,
        on_delete=models.PROTECT,
        related_name="province_source_records",
    )
    source_id = models.CharField(max_length=128)
    source_code = models.CharField(max_length=64)
    source_name = models.CharField(max_length=255)
    province = models.ForeignKey(
        Province,
        on_delete=models.PROTECT,
        related_name="source_records",
    )

    @property
    def release_year(self):
        return self.release.release_year

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(source_id=""),
                name="loc_prov_src_id_nonempty",
            ),
            models.CheckConstraint(
                condition=~Q(source_code=""),
                name="loc_prov_src_code_nonempty",
            ),
            models.CheckConstraint(
                condition=~Q(source_name=""),
                name="loc_prov_src_name_nonempty",
            ),
            models.UniqueConstraint(
                fields=("release", "source_id"),
                name="loc_prov_src_release_id_uniq",
            ),
            models.UniqueConstraint(
                fields=("release", "source_code"),
                name="loc_prov_src_release_code_uniq",
            ),
            models.UniqueConstraint(
                fields=("release", "province"),
                name="loc_prov_src_release_prov_uniq",
            ),
        ]

    def clean(self):
        super().clean()
        for field in ("source_id", "source_code", "source_name"):
            if not getattr(self, field, None):
                raise ValidationError({field: "This source value is required."})


class CitySourceRecord(models.Model):
    id = models.BigAutoField(primary_key=True)
    release = models.ForeignKey(
        GeographicDataRelease,
        on_delete=models.PROTECT,
        related_name="city_source_records",
    )
    source_id = models.CharField(max_length=128)
    source_code = models.CharField(max_length=64)
    source_name = models.CharField(max_length=255)
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name="source_records",
    )

    @property
    def release_year(self):
        return self.release.release_year

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(source_id=""),
                name="loc_city_src_id_nonempty",
            ),
            models.CheckConstraint(
                condition=~Q(source_code=""),
                name="loc_city_src_code_nonempty",
            ),
            models.CheckConstraint(
                condition=~Q(source_name=""),
                name="loc_city_src_name_nonempty",
            ),
            models.UniqueConstraint(
                fields=("release", "source_id"),
                name="loc_city_src_release_id_uniq",
            ),
            models.UniqueConstraint(
                fields=("release", "source_code"),
                name="loc_city_src_release_code_uniq",
            ),
            models.UniqueConstraint(
                fields=("release", "city"),
                name="loc_city_src_release_city_uniq",
            ),
        ]

    def clean(self):
        super().clean()
        for field in ("source_id", "source_code", "source_name"):
            if not getattr(self, field, None):
                raise ValidationError({field: "This source value is required."})
