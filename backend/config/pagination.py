"""Shared pagination policy for the MEDISA API."""

from rest_framework.pagination import PageNumberPagination


class MedisaPageNumberPagination(PageNumberPagination):
    """Use a predictable default page size with a bounded client override."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
