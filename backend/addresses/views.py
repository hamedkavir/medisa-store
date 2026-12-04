from django.http import Http404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from addresses.permissions import IsActiveCustomer
from addresses.serializers import CustomerAddressSerializer, CustomerAddressWriteSerializer
from addresses.services import (
    create_address,
    delete_address,
    get_owned_address,
    set_default_address,
    update_address,
)
from addresses.models import CustomerAddress


class AddressListCreateView(generics.ListAPIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)
    serializer_class = CustomerAddressSerializer
    queryset = CustomerAddress.objects.none()

    def get_queryset(self):
        return (
            CustomerAddress.objects.filter(user=self.request.user)
            .select_related("city", "city__province", "user")
            .order_by("-is_default", "-created_at", "-id")
        )

    def post(self, request, *args, **kwargs):
        serializer = CustomerAddressWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = create_address(request.user, serializer.validated_data)
        output = CustomerAddressSerializer(address, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)


class AddressDetailView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)

    def get(self, request, pk):
        address = get_owned_address(request.user, pk)
        return Response(CustomerAddressSerializer(address, context={"request": request}).data)

    def patch(self, request, pk):
        # Resolve ownership before validation so foreign and missing IDs both return 404.
        get_owned_address(request.user, pk)
        serializer = CustomerAddressWriteSerializer(
            data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        address = update_address(request.user, pk, serializer.validated_data)
        return Response(CustomerAddressSerializer(address, context={"request": request}).data)

    def delete(self, request, pk):
        result = delete_address(request.user, pk)
        replacement = result["replacement"]
        return Response({
            "message": "Address deleted.",
            "deleted_id": result["deleted_id"],
            "replacement": (
                CustomerAddressSerializer(replacement, context={"request": request}).data
                if replacement else None
            ),
        })


class AddressSetDefaultView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)

    def post(self, request, pk):
        address = set_default_address(request.user, pk)
        return Response(CustomerAddressSerializer(address, context={"request": request}).data)
