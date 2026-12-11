from django.urls import reverse

from .base import PEBaseTestCase, known_bug


class PublicApiTest(PEBaseTestCase):
    def test_only_approved_events_are_public(self):
        approved = self.make_approved_event()
        draft = self.make_event()
        response = self.client.get(reverse("pe_management:api_generic_approved_events"))
        self.assertEqual(response.status_code, 200)
        ids = [e["id"] for e in response.json()["results"]]
        self.assertIn(approved.pk, ids)
        self.assertNotIn(draft.pk, ids)

    def test_disabled_events_not_public(self):
        event = self.make_approved_event()
        event.is_active = False
        event.save()
        response = self.client.get(reverse("pe_management:api_generic_approved_events"))
        self.assertEqual(response.json()["count"], 0)

    def test_detail_of_draft_is_404(self):
        draft = self.make_event()
        response = self.client.get(
            reverse("pe_management:api_generic_approved_event", kwargs={"pk": draft.pk})
        )
        self.assertEqual(response.status_code, 404)

    @known_bug(
        "Le API pubbliche filtrano solo operator_evaluation_success=True: un "
        "evento con valutazione riaperta (operator_evaluation_date=None) resta "
        "pubblicato come approvato."
    )
    def test_reopened_event_not_public(self):
        event = self.make_approved_event()
        event.operator_evaluation_date = None
        event.save()
        response = self.client.get(reverse("pe_management:api_generic_approved_events"))
        self.assertEqual(response.json()["count"], 0)

    @known_bug(
        "CustomPagination: page_size non numerico genera ValueError "
        "(errore 500) in get_paginated_response."
    )
    def test_invalid_page_size(self):
        self.make_approved_event()
        self.client.raise_request_exception = False
        response = self.client.get(
            reverse("pe_management:api_generic_approved_events"), {"page_size": "abc"}
        )
        self.assertLess(response.status_code, 500)

    @known_bug(
        "CustomPagination: con page_size oltre max_page_size, per_page e "
        "total_pages vengono calcolati sul valore richiesto e non su quello "
        "effettivamente applicato (250)."
    )
    def test_page_size_over_max(self):
        self.make_approved_event()
        response = self.client.get(
            reverse("pe_management:api_generic_approved_events"), {"page_size": 1000}
        )
        self.assertEqual(response.json()["per_page"], 250)


class UserApiTest(PEBaseTestCase):
    def test_requires_authentication(self):
        response = self.client.get(reverse("pe_management:api_user_events"))
        self.assertIn(response.status_code, (401, 403))

    def test_only_own_events(self):
        mine = self.make_event()
        delegated = self.make_event(referent=self.other_user, created_by=self.referent)
        other = self.make_event(referent=self.other_user, created_by=self.other_user)
        self.login(self.referent)
        response = self.client.get(reverse("pe_management:api_user_events"))
        ids = {e["id"] for e in response.json()["results"]}
        self.assertEqual(ids, {mine.pk, delegated.pk})
        self.assertNotIn(other.pk, ids)


class OperatorApiTest(PEBaseTestCase):
    def url(self, slug="dip-a"):
        return reverse(
            "pe_management:api_evaluation_operator_events",
            kwargs={"structure_slug": slug},
        )

    def test_non_operator_forbidden(self):
        self.login(self.referent)
        self.assertEqual(self.client.get(self.url()).status_code, 403)

    def test_other_structure_forbidden(self):
        self.login(self.operator_b)
        self.assertEqual(self.client.get(self.url()).status_code, 403)

    def test_status_filters(self):
        to_handle = self.make_event(to_evaluate=True)
        self.make_data(to_handle)
        draft = self.make_event()
        approved = self.make_approved_event()
        self.login(self.operator)

        def ids(status):
            response = self.client.get(self.url(), {"status": status})
            return {e["id"] for e in response.json()["results"]}

        self.assertEqual(ids("to_handle"), {to_handle.pk})
        self.assertEqual(ids("draft"), {draft.pk})
        self.assertEqual(ids("approved"), {approved.pk})


class ManagerApiTest(PEBaseTestCase):
    def test_non_manager_forbidden(self):
        self.login(self.operator)
        response = self.client.get(
            reverse("pe_management:api_manager_events", kwargs={"structure_slug": "dip-a"})
        )
        self.assertEqual(response.status_code, 403)

    def test_manager_allowed(self):
        self.make_approved_event()
        self.login(self.manager)
        response = self.client.get(
            reverse("pe_management:api_manager_events", kwargs={"structure_slug": "dip-a"})
        )
        self.assertEqual(response.status_code, 200)
