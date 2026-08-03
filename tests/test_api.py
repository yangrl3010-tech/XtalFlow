import unittest

import httpx

from app.main import app


class XtalFlowApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        transport = httpx.ASGITransport(app=app)
        self.client = httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
            headers={"X-Demo-User": "demo_admin"},
        )
        await self.client.post("/api/demo/reset")

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_demo_endpoint_exposes_meeting_and_empty_workflow(self):
        response = await self.client.get("/api/demo")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["meeting"]["id"], "meeting_demo_001")
        self.assertEqual(payload["packages"], [])

    async def test_demo_snapshot_includes_computed_blocker_codes(self):
        await self.client.post("/api/meetings/meeting_demo_001/compile")
        response = await self.client.get("/api/demo")
        package = response.json()["packages"][0]
        self.assertEqual(
            package["blocker_codes"],
            [
                "missing_duration",
                "temperature_conflict",
                "unconfirmed_high_risk",
            ],
        )

    async def test_end_to_end_api_flow(self):
        compiled = await self.client.post("/api/meetings/meeting_demo_001/compile")
        self.assertEqual(compiled.status_code, 200)
        package_id = compiled.json()["id"]

        blocked = await self.client.post(
            f"/api/decision-packages/{package_id}/submit-review"
        )
        self.assertEqual(blocked.status_code, 200)
        denied = await self.client.post(
            f"/api/decision-packages/{package_id}/approve"
        )
        self.assertEqual(denied.status_code, 409)

        await self.client.post("/api/demo/reset")
        compiled = await self.client.post("/api/meetings/meeting_demo_001/compile")
        package_id = compiled.json()["id"]
        updated = await self.client.patch(
            f"/api/decision-packages/{package_id}",
            json={
                "duration_hours": 4,
                "temperature_c": 70,
                "resolve_temperature_conflict": True,
                "confirm_risk": True,
            },
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["blocker_codes"], [])

        await self.client.post(
            f"/api/decision-packages/{package_id}/submit-review"
        )
        approved = await self.client.post(
            f"/api/decision-packages/{package_id}/approve"
        )
        self.assertEqual(approved.json()["status"], "approved")

        submitted = await self.client.post(
            f"/api/decision-packages/{package_id}/experiments"
        )
        self.assertEqual(submitted.status_code, 200)
        run_id = submitted.json()["id"]
        await self.client.post(f"/api/experiments/{run_id}/advance")
        completed = await self.client.post(f"/api/experiments/{run_id}/advance")
        self.assertEqual(completed.json()["duplicate"], False)

        search = await self.client.get(
            "/api/knowledge/search", params={"q": "最佳 条件"}
        )
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.json()[0]["best_condition_id"], "C05")

    async def test_home_page_is_served(self):
        response = await self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("XtalFlow", response.text)

    async def test_api_requires_demo_identity(self):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as anonymous:
            response = await anonymous.get("/api/demo")
        self.assertEqual(response.status_code, 401)

    async def test_viewer_cannot_mutate_or_reset_workflow(self):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
            headers={"X-Demo-User": "viewer_001"},
        ) as viewer:
            read_response = await viewer.get("/api/demo")
            reset_response = await viewer.post("/api/demo/reset")
            compile_response = await viewer.post(
                "/api/meetings/meeting_demo_001/compile"
            )
        self.assertEqual(read_response.status_code, 200)
        self.assertEqual(reset_response.status_code, 403)
        self.assertEqual(compile_response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
