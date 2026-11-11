from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotAuthenticated
from rest_framework.generics import CreateAPIView, ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analysis.models import Alternative, AlternativeCriterionValue, Criterion, Project

from .serializers import AlternativeSerializer, CriterionSerializer, CriterionValueSerializer, ProjectSerializer


class SessionAuthenticationChallenge(SessionAuthentication):
    """SessionAuthentication dengan header tantangan WWW-Authenticate.

    DRF menurunkan NotAuthenticated menjadi 403 bila tidak ada authenticator
    yang menyediakan header tantangan; kelas ini memastikan klien anonim
    menerima 401 (Unauthorized) sesuai kontrak API.
    """

    def authenticate_header(self, request):
        return 'Session realm="api"'


class Api401Mixin:
    """View mixin: klien anonim menerima 401, bukan 403."""

    authentication_classes = [SessionAuthenticationChallenge]


class IsAuthenticatedStrict(IsAuthenticated):
    """Seperti IsAuthenticated, tetapi klien anonim menerima 401, bukan 403."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            raise NotAuthenticated()
        return True


class ProjectListCreateView(Api401Mixin, ListCreateAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticatedStrict]

    def get_queryset(self):
        return Project.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ProjectDetailView(Api401Mixin, RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticatedStrict]
    lookup_url_kwarg = "project_id"

    def get_queryset(self):
        return Project.objects.filter(owner=self.request.user)


class ProjectCriteriaView(Api401Mixin, ListCreateAPIView):
    serializer_class = CriterionSerializer
    permission_classes = [IsAuthenticatedStrict]
    lookup_url_kwarg = "project_id"

    def get_project(self):
        return get_object_or_404(Project, id=self.kwargs["project_id"], owner=self.request.user)

    def get_queryset(self):
        return Criterion.objects.filter(project=self.get_project())

    def perform_create(self, serializer):
        serializer.save(project=self.get_project())


class ProjectAlternativesView(Api401Mixin, ListCreateAPIView):
    serializer_class = AlternativeSerializer
    permission_classes = [IsAuthenticatedStrict]

    def get_project(self):
        return get_object_or_404(Project, id=self.kwargs["project_id"], owner=self.request.user)

    def get_queryset(self):
        return Alternative.objects.filter(project=self.get_project())

    def perform_create(self, serializer):
        serializer.save(project=self.get_project())


class ProjectValuesView(Api401Mixin, CreateAPIView):
    serializer_class = CriterionValueSerializer
    permission_classes = [IsAuthenticatedStrict]

    def post(self, request, *args, **kwargs):
        project = get_object_or_404(Project, id=kwargs["project_id"], owner=request.user)
        payload = request.data.get("values", request.data)
        if not isinstance(payload, list):
            return Response({"values": ["Expected a list of value entries."]}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=payload, many=True)
        serializer.is_valid(raise_exception=True)
        for entry in serializer.validated_data:
            if entry["alternative"].project_id != project.id or entry["criterion"].project_id != project.id:
                return Response({"detail": "All values must belong to the selected project."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            values = [
                AlternativeCriterionValue(
                    alternative=entry["alternative"],
                    criterion=entry["criterion"],
                    value=entry["value"],
                    source=entry["source"],
                )
                for entry in serializer.validated_data
            ]
            AlternativeCriterionValue.objects.bulk_create(values)

        return Response(self.get_serializer(values, many=True).data, status=status.HTTP_201_CREATED)
