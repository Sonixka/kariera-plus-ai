import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.routers.ai import router


class TestAISearchWorkType(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()

    @patch(
        "backend.routers.ai.search_jobs",
        return_value=[
            {"title": "Remote role", "workplace_type": "Remote"},
            {"title": "Office role", "workplace_type": "On-site"},
            {"title": "Part-time role", "employment_type": "Part time"},
        ],
    )
    def test_work_type_filters_search_results(self, _search_jobs):
        response = self.client.post(
            "/ai/search",
            json={
                "position": "developer",
                "workType": "remote",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [job["title"] for job in response.json()["jobs"]],
            ["Remote role"],
        )

    def test_unknown_work_type_is_rejected(self):
        response = self.client.post(
            "/ai/search",
            json={"position": "developer", "workType": "contract"},
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
