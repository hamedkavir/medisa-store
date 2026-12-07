from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse

from payments.models import CODCollection, CardTransferSubmission, Payment, PaymentEvent


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "attempt_number", "amount_toman", "status", "gateway", "created_at")
    list_filter = ("status", "gateway")
    search_fields = ("=order__order_number", "gateway_transaction_id", "gateway_reference")
    readonly_fields = tuple(field.name for field in Payment._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("payments.view_payment")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentEvent)
class PaymentEventAdmin(admin.ModelAdmin):
    list_display = ("payment", "event_type", "outcome", "actor", "created_at")
    readonly_fields = tuple(field.name for field in PaymentEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("payments.view_paymentevent")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CardTransferSubmission)
class CardTransferSubmissionAdmin(admin.ModelAdmin):
    list_display = ("payment", "transferred_amount_toman", "submitted_by", "approved", "created_at")
    readonly_fields = tuple(field.name for field in CardTransferSubmission._meta.fields) + ("receipt_preview",)

    @admin.display(description="تصویر رسید")
    def receipt_preview(self, obj):
        url = reverse("api-v1:card-transfer-receipt", kwargs={"pk": obj.pk})
        return format_html('<a href="{}" target="_blank" rel="noopener">مشاهده رسید</a>', url)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("payments.review_cardtransfersubmission")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CODCollection)
class CODCollectionAdmin(admin.ModelAdmin):
    list_display = ("payment", "amount_toman", "collected_at", "recorded_by", "voided_at")
    readonly_fields = tuple(field.name for field in CODCollection._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("payments.view_codcollection")

    def has_delete_permission(self, request, obj=None):
        return False
