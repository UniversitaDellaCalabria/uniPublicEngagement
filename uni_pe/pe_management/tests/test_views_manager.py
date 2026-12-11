from django.core import mail
from django.urls import reverse
from django.utils import timezone

from organizational_area.models import OrganizationalStructureOfficeEmployeeFilter
from pe_management.models import PublicEngagementEvent

from .base import PEBaseTestCase, days, known_bug


class ManagerAccessTest(PEBaseTestCase):
    def test_non_manager_denied(self):
        self.login(self.operator)
        response = self.client.get(reverse("pe_management:manager_management"))
        self.assertRedirects(
            response, reverse("pe_management:dashboard"), fetch_redirect_response=False
        )

    def test_manager_dashboard(self):
        self.login(self.manager)
        response = self.client.get(reverse("pe_management:manager_management"))
        self.assertEqual(response.status_code, 200)

    def test_unknown_structure_404(self):
        self.login(self.manager)
        response = self.client.get(
            reverse("pe_management:manager_events", kwargs={"structure_slug": "nessuna"})
        )
        self.assertEqual(response.status_code, 404)


class ManagerNewEventTest(PEBaseTestCase):
    def setUp(self):
        self.login(self.manager)
        session = self.client.session
        session["referent"] = self.referent.pk
        session.save()
        self.url = reverse(
            "pe_management:manager_new_event_basic_info",
            kwargs={"structure_slug": "dip-a"},
        )

    def test_form_page(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_create_past_event(self):
        start = timezone.now() - days(10)
        self.client.post(
            self.url, self.event_form_payload(start, start + days(1), title="Ex post")
        )
        event = PublicEngagementEvent.objects.get(title="Ex post")
        self.assertTrue(event.created_by_manager)
        self.assertEqual(event.referent, self.referent)


class ManagerEventTest(PEBaseTestCase):
    def _url(self, name, event, **kwargs):
        return reverse(
            f"pe_management:{name}",
            kwargs={"structure_slug": event.structure.slug, "event_id": event.pk, **kwargs},
        )

    @known_bug(
        "Su un evento creato dal manager e ancora senza dati, il decoratore "
        "is_editable_by_manager chiama check_user_filters, che accede a "
        "event.data e solleva RelatedObjectDoesNotExist: il manager non può "
        "inserire i dati delle proprie iniziative."
    )
    def test_manager_event_data_page_without_data(self):
        event = self.make_past_event(created_by_manager=True, created_by=self.manager)
        self.login(self.manager)
        self.client.raise_request_exception = False
        response = self.client.get(self._url("manager_event_data", event))
        self.assertEqual(response.status_code, 200)

    def test_manager_edits_approved_event_data(self):
        event = self.make_approved_event()
        self.login(self.manager)
        self.client.post(
            self._url("manager_event_data", event),
            self.data_form_payload(description="Dati manager"),
        )
        event.refresh_from_db()
        self.assertEqual(event.data.description, "Dati manager")
        self.assertTrue(event.edited_by_manager)
        # notifica agli operatori della struttura
        recipients = [addr for m in mail.outbox for addr in m.to]
        self.assertIn(self.operator.email, recipients)

    def test_manager_cannot_edit_not_approved_event(self):
        event = self.make_event(to_evaluate=True)
        self.make_data(event)
        self.login(self.manager)
        self.client.post(
            self._url("manager_event_data", event),
            self.data_form_payload(description="Dati manager"),
        )
        event.data.refresh_from_db()
        self.assertEqual(event.data.description, "Descrizione")

    def test_manager_filter_blocks_event(self):
        event = self.make_approved_event()
        OrganizationalStructureOfficeEmployeeFilter.objects.create(
            office_employee=self.manager_employee, event_type=self.event_type_2
        )
        self.login(self.manager)
        self.client.post(
            self._url("manager_event_data", event),
            self.data_form_payload(description="Dati manager"),
        )
        event.data.refresh_from_db()
        self.assertEqual(event.data.description, "Descrizione")

    def test_disable_and_enable(self):
        event = self.make_approved_event()
        self.login(self.manager)
        url = self._url("manager_event_enable_disable", event)
        self.client.post(url, {"notes": "Non idonea"})
        event.refresh_from_db()
        self.assertFalse(event.is_active)
        self.assertEqual(event.disabled_notes, "Non idonea")
        self.client.post(url, {"notes": "Riabilitata"})
        event.refresh_from_db()
        self.assertTrue(event.is_active)

    def test_disable_requires_notes(self):
        event = self.make_approved_event()
        self.login(self.manager)
        self.client.post(self._url("manager_event_enable_disable", event), {})
        event.refresh_from_db()
        self.assertTrue(event.is_active)

    def test_manager_report_on_approved_past_event(self):
        event = self.make_approved_event(past=True)
        self.login(self.manager)
        self.client.post(
            self._url("manager_event_report", event), self.report_form_payload()
        )
        event.refresh_from_db()
        self.assertTrue(event.report.edited_by_manager)
        self.assertTrue(event.edited_by_manager)


class ManagerExportTest(PEBaseTestCase):
    def test_export_all_structures(self):
        e1 = self.make_approved_event(past=True)
        e2 = self.make_approved_event(past=True, structure=self.structure_b)
        self.login(self.manager)
        response = self.client.post(
            reverse("pe_management:manager_export"),
            {"year": e1.start.year, "file_format": "csv"},
        )
        lines = response.content.decode().splitlines()
        ids = {line.split(",")[0] for line in lines[1:]}
        self.assertEqual(ids, {str(e1.pk), str(e2.pk)})

    def test_export_no_results(self):
        self.login(self.manager)
        response = self.client.post(
            reverse("pe_management:manager_export"), {"year": 2000, "file_format": "csv"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.get("Content-Type"), "text/csv")
