from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.analysis.models import Alternative, Criterion, Project


class ProjectApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="owner", password="test-password"
        )
        self.other_user = user_model.objects.create_user(
            username="other", password="test-password"
        )
        self.client.force_authenticate(self.user)
        self.project = Project.objects.create(owner=self.user, name="Anxiety study")
        self.criterion = Criterion.objects.create(
            project=self.project,
            name="anxiety_score",
            type=Criterion.CriterionType.BENEFIT,
            weight=1.0,
        )
        self.alternative = Alternative.objects.create(
            project=self.project, label="Student A"
        )

    def test_project_list_only_returns_owned_projects(self):
        Project.objects.create(owner=self.other_user, name="Private project")

        response = self.client.get("/api/v1/projects/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(self.project.id))
        self.assertEqual(response.data["results"][0]["owner"], str(self.user.id))

    def test_project_detail_hides_other_users_project(self):
        private_project = Project.objects.create(
            owner=self.other_user, name="Private project"
        )

        response = self.client.get(f"/api/v1/projects/{private_project.id}/")

        self.assertEqual(response.status_code, 404)

    def test_project_creation_assigns_authenticated_owner(self):
        response = self.client.post(
            "/api/v1/projects/", {"name": "New project", "description": "Setup"}, format="json"
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner"], str(self.user.id))
        self.assertTrue(Project.objects.filter(name="New project", owner=self.user).exists())

    def test_values_endpoint_persists_contract_fields(self):
        response = self.client.post(
            f"/api/v1/projects/{self.project.id}/values/",
            {
                "values": [
                    {
                        "alternative": str(self.alternative.id),
                        "criterion": str(self.criterion.id),
                        "raw_value": 8.5,
                        "source": "import",
                    }
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data[0]["raw_value"], 8.5)
        self.assertEqual(response.data[0]["source"], "import")

    def test_unauthenticated_project_list_is_rejected(self):
        self.client.force_authenticate(None)

        response = self.client.get("/api/v1/projects/")

        self.assertEqual(response.status_code, 401)