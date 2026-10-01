from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.generics import CreateAPIView, ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analysis.models import Alternative, AlternativeCriterionValue, Criterion, Project

from .serializers import AlternativeSerializer, CriterionSerializer, CriterionValueSerializer, ProjectSerializer


class ProjectListCreateView(ListCreateAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Project.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ProjectDetailView(RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "project_id"

    def get_queryset(self):
        return Project.objects.filter(owner=self.request.user)


class ProjectCriteriaView(ListCreateAPIView):
    serializer_class = CriterionSerializer
    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "project_id"

    def get_project(self):
        return get_object_or_404(Project, id=self.kwargs["project_id"], owner=self.request.user)

    def get_queryset(self):
        return Criterion.objects.filter(project=self.get_project())

    def perform_create(self, serializer):
        serializer.save(project=self.get_project())


class ProjectAlternativesView(ListCreateAPIView):
    serializer_class = AlternativeSerializer
    permission_classes = [IsAuthenticated]

    def get_project(self):
        return get_object_or_404(Project, id=self.kwargs["project_id"], owner=self.request.user)

    def get_queryset(self):
        return Alternative.objects.filter(project=self.get_project())

    def perform_create(self, serializer):
        serializer.save(project=self.get_project())


class ProjectValuesView(CreateAPIView):
    serializer_class = CriterionValueSerializer
    permission_classes = [IsAuthenticated]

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
