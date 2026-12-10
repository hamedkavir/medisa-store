"""Versioned API URL configuration."""

from django.urls import path

from accounts.views import CurrentUserView, CsrfTokenView, LogoutView, OTPRequestView, OTPVerifyView, StaffLoginView
from addresses.views import AddressDetailView, AddressListCreateView, AddressSetDefaultView
from config.api_views import HealthCheckView
from locations.views import CityListView, ProvinceListView
from catalog.public_api import PublicBrandList, PublicCategoryList, PublicCollectionList, PublicProductDetail, PublicProductList
from catalog.admin_taxonomy_api import (
    AttributeDetailView,
    AttributeListCreateView,
    AttributeOptionDeactivateView,
    AttributeOptionDetailView,
    AttributeOptionListCreateView,
    CategoryAttributeDetailView,
    CategoryAttributeListCreateView,
    CollectionDeactivateView,
    CollectionDetailView,
    CollectionListCreateView,
    CollectionProductDetailView,
    CollectionProductsView,
)
from wishlists.views import WishlistItemDeleteView, WishlistMergeView, WishlistView
from catalog.admin_api import (
    AdminBrandDeactivateView,
    AdminBrandDetailView,
    AdminBrandListCreateView,
    AdminCategoryDeactivateView,
    AdminCategoryDetailView,
    AdminCategoryListCreateView,
    AdminProductDeactivateView,
    AdminProductDetailView,
    AdminProductListCreateView,
)
from inventory.admin_api import (
    ChangeStockConditionView,
    InventoryBalanceListView,
    RecordStockMovementView,
    StockMovementListView,
    WarehouseDetailView,
    WarehouseListCreateView,
    WarehouseTransferCloseShortageView,
    WarehouseTransferDetailView,
    WarehouseTransferDispatchView,
    WarehouseTransferLineDetailView,
    WarehouseTransferLineListCreateView,
    WarehouseTransferListCreateView,
    WarehouseTransferReceiptListCreateView,
)

from accounts.admin_customer_api import (
    AdminCustomerAddressListView,
    AdminCustomerDetailView,
    AdminCustomerListView,
    AdminCustomerOrderListView,
)
from orders.admin_api import (
    AdminOrderDetailView,
    AdminOrderEventListView,
    AdminOrderItemListView,
    AdminOrderListView,
)
from payments.admin_api import (
    AdminPaymentDetailView,
    AdminPaymentEventListView,
    AdminPaymentListView,
)

from catalog.admin_variant_media_api import (
    AdminProductMediaListCreateView,
    AdminProductMediaSetPrimaryView,
    AdminProductVariantDeactivateView,
    AdminProductVariantDetailView,
    AdminProductVariantListCreateView,
    AdminVariantMediaListCreateView,
    AdminVariantMediaSetPrimaryView,
)
from payments.admin_transfer_queue_api import AdminCardTransferQueueView

from orders.views import (
    CartItemDetailView, CartMergeView, CartView, CODCollectionView,
    CODCollectionVoidView, CODConfirmView, CardTransferReceiptView,
    CardTransferReviewView, CardTransferSubmissionView, CheckoutView,
    GatewayCallbackView, GuestCartCreateView, OnlinePaymentRetryView,
    AmbiguousPaymentReconciliationView, OrderCancelView, OrderDetailView, OrderListView, StaffOrderCancelView,
)


app_name = "api"

urlpatterns = [
    path("catalog/categories/", PublicCategoryList.as_view(), name="catalog-categories"),
    path("catalog/brands/", PublicBrandList.as_view(), name="catalog-brands"),
    path("catalog/collections/", PublicCollectionList.as_view(), name="catalog-collections"),
    path("catalog/products/", PublicProductList.as_view(), name="catalog-products"),
    path("catalog/products/<str:slug>/", PublicProductDetail.as_view(), name="catalog-product-detail"),
    path("wishlist/", WishlistView.as_view(), name="wishlist"),
    path("wishlist/items/<uuid:pk>/", WishlistItemDeleteView.as_view(), name="wishlist-item"),
    path("wishlist/merge/", WishlistMergeView.as_view(), name="wishlist-merge"),
    path("health/", HealthCheckView.as_view(), name="health"),
    path("auth/csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("auth/me/", CurrentUserView.as_view(), name="auth-me"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/otp/request/", OTPRequestView.as_view(), name="auth-otp-request"),
    path("auth/otp/verify/", OTPVerifyView.as_view(), name="auth-otp-verify"),
    path("auth/staff/login/", StaffLoginView.as_view(), name="auth-staff-login"),
    path("account/addresses/", AddressListCreateView.as_view(), name="account-addresses"),
    path("account/addresses/<int:pk>/", AddressDetailView.as_view(), name="account-address-detail"),
    path("account/addresses/<int:pk>/set-default/", AddressSetDefaultView.as_view(), name="account-address-set-default"),
    path("locations/provinces/", ProvinceListView.as_view(), name="locations-provinces"),
    path("locations/cities/", CityListView.as_view(), name="locations-cities"),
    path("cart/guest/", GuestCartCreateView.as_view(), name="cart-guest-create"),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/items/<uuid:pk>/", CartItemDetailView.as_view(), name="cart-item-detail"),
    path("cart/merge/", CartMergeView.as_view(), name="cart-merge"),
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("orders/", OrderListView.as_view(), name="orders"),
    path("orders/<uuid:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<uuid:pk>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    path("orders/<uuid:pk>/payments/retry/", OnlinePaymentRetryView.as_view(), name="order-payment-retry"),
    path("orders/<uuid:pk>/card-transfer-submissions/", CardTransferSubmissionView.as_view(), name="card-transfer-submit"),
    path("orders/<uuid:pk>/cod/confirm/", CODConfirmView.as_view(), name="order-cod-confirm"),
    path("payments/gateway/callback/", GatewayCallbackView.as_view(), name="payment-gateway-callback"),
    path("staff/orders/<uuid:pk>/cancel/", StaffOrderCancelView.as_view(), name="staff-order-cancel"),
    path("staff/card-transfer-submissions/<uuid:pk>/review/", CardTransferReviewView.as_view(), name="card-transfer-review"),
    path("staff/card-transfer-submissions/<uuid:pk>/receipt/", CardTransferReceiptView.as_view(), name="card-transfer-receipt"),
    path("staff/payments/<uuid:pk>/cod-collections/", CODCollectionView.as_view(), name="cod-collection"),
    path("staff/payments/<uuid:payment_id>/resolve-no-transaction/", AmbiguousPaymentReconciliationView.as_view(), name="payment-resolve-no-transaction"),
    path("staff/cod-collections/<uuid:pk>/void/", CODCollectionVoidView.as_view(), name="cod-collection-void"),
    path(
        "admin/catalog/products/",
        AdminProductListCreateView.as_view(),
        name="admin-product-list",
    ),
    path(
        "admin/catalog/products/<uuid:pk>/",
        AdminProductDetailView.as_view(),
        name="admin-product-detail",
    ),
    path(
        "admin/catalog/products/<uuid:pk>/deactivate/",
        AdminProductDeactivateView.as_view(),
        name="admin-product-deactivate",
    ),

    path(
        "admin/catalog/categories/",
        AdminCategoryListCreateView.as_view(),
        name="admin-category-list",
    ),
    path(
        "admin/catalog/categories/<uuid:pk>/",
        AdminCategoryDetailView.as_view(),
        name="admin-category-detail",
    ),
    path(
        "admin/catalog/categories/<uuid:pk>/deactivate/",
        AdminCategoryDeactivateView.as_view(),
        name="admin-category-deactivate",
    ),
    path(
        "admin/catalog/brands/",
        AdminBrandListCreateView.as_view(),
        name="admin-brand-list",
    ),
    path(
        "admin/catalog/brands/<uuid:pk>/",
        AdminBrandDetailView.as_view(),
        name="admin-brand-detail",
    ),
    path(
        "admin/catalog/brands/<uuid:pk>/deactivate/",
        AdminBrandDeactivateView.as_view(),
        name="admin-brand-deactivate",
    ),

    path("admin/catalog/collections/", CollectionListCreateView.as_view(), name="admin-collection-list"),
    path("admin/catalog/collections/<uuid:pk>/", CollectionDetailView.as_view(), name="admin-collection-detail"),
    path("admin/catalog/collections/<uuid:pk>/deactivate/", CollectionDeactivateView.as_view(), name="admin-collection-deactivate"),
    path("admin/catalog/collections/<uuid:pk>/products/", CollectionProductsView.as_view(), name="admin-collection-products"),
    path("admin/catalog/collections/<uuid:pk>/products/<uuid:product_id>/", CollectionProductDetailView.as_view(), name="admin-collection-product-detail"),
    path("admin/catalog/attributes/", AttributeListCreateView.as_view(), name="admin-attribute-list"),
    path("admin/catalog/attributes/<uuid:pk>/", AttributeDetailView.as_view(), name="admin-attribute-detail"),
    path("admin/catalog/attributes/<uuid:pk>/options/", AttributeOptionListCreateView.as_view(), name="admin-attribute-options"),
    path("admin/catalog/attributes/<uuid:pk>/options/<uuid:option_id>/", AttributeOptionDetailView.as_view(), name="admin-attribute-option-detail"),
    path("admin/catalog/attributes/<uuid:pk>/options/<uuid:option_id>/deactivate/", AttributeOptionDeactivateView.as_view(), name="admin-attribute-option-deactivate"),
    path("admin/catalog/categories/<uuid:category_id>/attributes/", CategoryAttributeListCreateView.as_view(), name="admin-category-attributes"),
    path("admin/catalog/categories/<uuid:category_id>/attributes/<uuid:attribute_id>/", CategoryAttributeDetailView.as_view(), name="admin-category-attribute-detail"),

    path("admin/inventory/warehouses/", WarehouseListCreateView.as_view(), name="admin-warehouse-list"),
    path("admin/inventory/warehouses/<uuid:pk>/", WarehouseDetailView.as_view(), name="admin-warehouse-detail"),
    path("admin/inventory/balances/", InventoryBalanceListView.as_view(), name="admin-inventory-balances"),
    path("admin/inventory/movements/", StockMovementListView.as_view(), name="admin-stock-movements"),
    path("admin/inventory/movements/record/", RecordStockMovementView.as_view(), name="admin-stock-movement-record"),
    path("admin/inventory/conditions/change/", ChangeStockConditionView.as_view(), name="admin-stock-condition-change"),
    path("admin/inventory/transfers/", WarehouseTransferListCreateView.as_view(), name="admin-warehouse-transfer-list"),
    path("admin/inventory/transfers/<uuid:pk>/", WarehouseTransferDetailView.as_view(), name="admin-warehouse-transfer-detail"),
    path("admin/inventory/transfers/<uuid:transfer_id>/lines/", WarehouseTransferLineListCreateView.as_view(), name="admin-warehouse-transfer-lines"),
    path("admin/inventory/transfers/<uuid:transfer_id>/lines/<uuid:line_id>/", WarehouseTransferLineDetailView.as_view(), name="admin-warehouse-transfer-line-detail"),
    path("admin/inventory/transfers/<uuid:transfer_id>/dispatch/", WarehouseTransferDispatchView.as_view(), name="admin-warehouse-transfer-dispatch"),
    path("admin/inventory/transfers/<uuid:transfer_id>/receipts/", WarehouseTransferReceiptListCreateView.as_view(), name="admin-warehouse-transfer-receipts"),
    path("admin/inventory/transfers/<uuid:transfer_id>/close-shortage/", WarehouseTransferCloseShortageView.as_view(), name="admin-warehouse-transfer-close-shortage"),

    path("admin/customers/", AdminCustomerListView.as_view(), name="admin-customer-list"),
    path("admin/customers/<int:pk>/", AdminCustomerDetailView.as_view(), name="admin-customer-detail"),
    path("admin/customers/<int:pk>/addresses/", AdminCustomerAddressListView.as_view(), name="admin-customer-addresses"),
    path("admin/customers/<int:pk>/orders/", AdminCustomerOrderListView.as_view(), name="admin-customer-orders"),
    path("admin/orders/", AdminOrderListView.as_view(), name="admin-order-list"),
    path("admin/orders/<uuid:pk>/", AdminOrderDetailView.as_view(), name="admin-order-detail"),
    path("admin/orders/<uuid:pk>/items/", AdminOrderItemListView.as_view(), name="admin-order-items"),
    path("admin/orders/<uuid:pk>/events/", AdminOrderEventListView.as_view(), name="admin-order-events"),
    path("admin/payments/", AdminPaymentListView.as_view(), name="admin-payment-list"),
    path("admin/payments/<uuid:pk>/", AdminPaymentDetailView.as_view(), name="admin-payment-detail"),
    path("admin/payments/<uuid:pk>/events/", AdminPaymentEventListView.as_view(), name="admin-payment-events"),

    path("admin/catalog/products/<uuid:product_id>/variants/", AdminProductVariantListCreateView.as_view(), name="admin-product-variants"),
    path("admin/catalog/variants/<uuid:pk>/", AdminProductVariantDetailView.as_view(), name="admin-product-variant-detail"),
    path("admin/catalog/variants/<uuid:pk>/deactivate/", AdminProductVariantDeactivateView.as_view(), name="admin-product-variant-deactivate"),
    path("admin/catalog/products/<uuid:product_id>/media/", AdminProductMediaListCreateView.as_view(), name="admin-product-media"),
    path("admin/catalog/products/<uuid:product_id>/media/<uuid:media_id>/set-primary/", AdminProductMediaSetPrimaryView.as_view(), name="admin-product-media-set-primary"),
    path("admin/catalog/variants/<uuid:variant_id>/media/", AdminVariantMediaListCreateView.as_view(), name="admin-variant-media"),
    path("admin/catalog/variants/<uuid:variant_id>/media/<uuid:media_id>/set-primary/", AdminVariantMediaSetPrimaryView.as_view(), name="admin-variant-media-set-primary"),
    path("admin/card-transfer-submissions/", AdminCardTransferQueueView.as_view(), name="admin-card-transfer-queue"),
]
