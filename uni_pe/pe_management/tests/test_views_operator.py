from django.core import mail
from django.urls import reverse
from django.utils import timezone

from pe_management.models import PublicEngagementAnnualMonitoring, PublicEngagementEvent

from .base import PEBaseTestCase, known_bug


class OperatorAccessTest(PEBaseTestCase):
    def test_non_operator_denied(self):
        self.login(self.referent)
        response = self.client.get(
            reverse("pe_management:operator_events", kwargs={"structure_slug": "dip-a"})
        )
        self.assertRedirects(
            response, reverse("pe_management:dashboard"), fetch_redirect_response=False
        )

    def test_operator_of_other_structure_denied(self):
        self.login(self.operator_b)
        response = self.client.get(
            reverse("pe_management:operator_events", kwargs={"structure_slug": "dip-a"})
        )
        self.assertEqual(response.status_code, 302)

    def test_operator_sees_own_structure(self):
        self.login(self.operator)
        response = self.client.get(
            reverse("pe_management:operator_events", kwargs={"structure_slug": "dip-a"})
        )
        self.assertEqual(response.status_code, 200)

    def test_event_of_other_structure_not_visible(self):
        event = self.make_event(structure=self.structure_b)
        self.login(self.operator)
        response = self.client.get(
            reverse(
                "pe_management:operator_event",
                kwargs={"structure_slug": "dip-a", "event_id": event.pk},
            )
        )
        self.assertRedirects(
            response,
            reverse("pe_management:operator_events", kwargs={"structure_slug": "dip-a"}),
            fetch_redirect_response=False,
        )


class OperatorWorkflowTest(PEBaseTestCase):
    def _url(self, name, event, **kwargs):
        return reverse(
            f"pe_management:{name}",
            kwargs={"structure_slug": event.structure.slug, "event_id": event.pk, **kwargs},
        )

    def make_requested_event(self, **kwargs):
        event = self.make_event(to_evaluate=True, **kwargs)
        self.make_data(event)
        return event

    def test_take_event(self):
        event = self.make_requested_event()
        self.login(self.operator)
        self.client.post(self._url("operator_take_event", event))
        event.refresh_from_db()
        self.assertEqual(event.operator_taken_by, self.operator)
        self.assertIsNotNone(event.operator_taken_date)
        self.assertEqual(len(mail.outbox), 1)

    def test_cannot_take_draft(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.operator)
        self.client.post(self._url("operator_take_event", event))
        event.refresh_from_db()
        self.assertIsNone(event.operator_taken_date)

    def test_positive_evaluation(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_evaluation", event), {"success": "True"}
        )
        event.refresh_from_db()
        self.assertTrue(event.operator_evaluation_success)
        self.assertTrue(event.has_been_approved())
        recipients = [addr for m in mail.outbox for addr in m.to]
        self.assertIn("managers@testserver", recipients)
        self.assertIn(self.referent.email, recipients)

    def test_positive_evaluation_notifies_promo_channels(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        event.data.promo_channel.add(self.promo_channel)
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_evaluation", event), {"success": "True"}
        )
        recipients = [addr for m in mail.outbox for addr in m.to]
        self.assertIn("comunicazione@testserver", recipients)

    def test_negative_evaluation(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_evaluation", event),
            {"success": "False", "notes": "Non pertinente"},
        )
        event.refresh_from_db()
        self.assertFalse(event.operator_evaluation_success)
        self.assertTrue(event.has_been_rejected())
        self.assertEqual(event.operator_notes, "Non pertinente")

    def test_negative_evaluation_requires_notes(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_evaluation", event), {"success": "False"}
        )
        event.refresh_from_db()
        self.assertIsNone(event.operator_evaluation_date)

    def test_reopen_evaluation(self):
        event = self.make_approved_event()
        self.login(self.operator)
        self.client.post(self._url("operator_event_reopen_evaluation", event))
        event.refresh_from_db()
        self.assertIsNone(event.operator_evaluation_date)
        self.assertTrue(event.is_ready_for_evaluation())

    def test_edit_basic_info_marks_edited(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_basic_info", event),
            self.event_form_payload(event.start, event.end, title="Titolo operatore"),
        )
        event.refresh_from_db()
        self.assertEqual(event.title, "Titolo operatore")
        self.assertTrue(event.edited_by_operator)

    def test_edit_data_keeps_creator(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_data", event),
            self.data_form_payload(description="Dati operatore"),
        )
        event.refresh_from_db()
        self.assertEqual(event.data.description, "Dati operatore")
        self.assertTrue(event.edited_by_operator)

    @known_bug(
        "management.event_data sovrascrive data.created_by con l'operatore/"
        "manager a ogni modifica, perdendo il compilatore originale."
    )
    def test_edit_data_preserves_created_by(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        self.login(self.operator)
        self.client.post(
            self._url("operator_event_data", event),
            self.data_form_payload(description="Dati operatore"),
        )
        event.data.refresh_from_db()
        self.assertEqual(event.data.created_by, self.referent)

    @known_bug(
        "management.event_structures_delete/event_people_delete restituiscono "
        "sempre un redirect a 'manager_event': l'operatore di struttura viene "
        "mandato su una pagina per cui non ha i permessi."
    )
    def test_structure_delete_redirects_to_operator_page(self):
        event = self.make_requested_event(operator_taken_date=timezone.now())
        event.data.involved_structure.add(self.structure_b)
        self.login(self.operator)
        response = self.client.post(
            self._url(
                "operator_event_structures_delete",
                event,
                structure_id=self.structure_b.pk,
            )
        )
        self.assertFalse(event.data.involved_structure.exists())
        self.assertRedirects(
            response,
            self._url("operator_event", event),
            fetch_redirect_response=False,
        )

    @known_bug(
        "Il decoratore has_report_editable_by_operator, in caso di diniego, "
        "mostra il messaggio di has_report_editable_by_manager(): con anno di "
        "monitoraggio chiuso il messaggio è vuoto e Django lo scarta: "
        "l'operatore viene rediretto senza alcuna spiegazione."
    )
    def test_report_denied_message(self):
        event = self.make_approved_event(past=True)
        PublicEngagementAnnualMonitoring.objects.update(is_active=False)
        self.login(self.operator)
        response = self.client.get(
            self._url("operator_event_report", event), follow=True
        )
        self.assertRedirects(response, self._url("operator_event", event))
        messages = [str(m) for m in response.context["messages"]]
        self.assertTrue(messages)
        self.assertTrue(all(messages), messages)


class OperatorExportTest(PEBaseTestCase):
    def setUp(self):
        self.event = self.make_approved_event(past=True)
        self.url = reverse(
            "pe_management:operator_export", kwargs={"structure_slug": "dip-a"}
        )
        self.login(self.operator)

    def test_csv(self):
        response = self.client.post(
            self.url, {"year": self.event.start.year, "file_format": "csv"}
        )
        self.assertEqual(response["Content-Type"], "text/csv")

    def test_xlsx(self):
        response = self.client.post(
            self.url, {"year": self.event.start.year, "file_format": "xlsx"}
        )
        self.assertIn("spreadsheetml", response["Content-Type"])

    def test_only_own_structure(self):
        other = self.make_approved_event(past=True, structure=self.structure_b)
        response = self.client.post(
            self.url, {"year": self.event.start.year, "file_format": "csv"}
        )
        content = response.content.decode()
        self.assertNotIn(f"\r\n{other.pk},", content)

    @known_bug(
        "export: con file_format diverso da csv/xlsx la variabile response "
        "non viene assegnata (UnboundLocalError, errore 500)."
    )
    def test_unknown_format(self):
        self.client.raise_request_exception = False
        response = self.client.post(
            self.url, {"year": self.event.start.year, "file_format": "pdf"}
        )
        self.assertLess(response.status_code, 500)

    @known_bug(
        "export: l'anno non viene validato, un valore non numerico genera "
        "un errore 500 nella query start__year."
    )
    def test_invalid_year(self):
        self.client.raise_request_exception = False
        response = self.client.post(self.url, {"year": "abc", "file_format": "csv"})
        self.assertLess(response.status_code, 500)


class PatronageWorkflowTest(PEBaseTestCase):
    def test_take_event(self):
        event = self.make_approved_event()
        event.data.patronage_requested = True
        event.data.save()
        self.login(self.patronage_operator)
        self.client.post(
            reverse(
                "pe_management:patronage_operator_take_event",
                kwargs={"structure_slug": "dip-a", "event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertEqual(event.patronage_operator_taken_by, self.patronage_operator)

    def test_evaluation_operator_cannot_take_patronage(self):
        event = self.make_approved_event()
        event.data.patronage_requested = True
        event.data.save()
        self.login(self.operator)
        self.client.post(
            reverse(
                "pe_management:patronage_operator_take_event",
                kwargs={"structure_slug": "dip-a", "event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertIsNone(event.patronage_operator_taken_date)

    def test_grant_patronage(self):
        event = self.make_approved_event()
        event.data.patronage_requested = True
        event.data.save()
        event.patronage_operator_taken_date = timezone.now()
        event.save()
        self.login(self.patronage_operator)
        self.client.post(
            reverse(
                "pe_management:patronage_operator_event_evaluation",
                kwargs={"structure_slug": "dip-a", "event_id": event.pk},
            ),
            {"success": "True"},
        )
        event = PublicEngagementEvent.objects.get(pk=event.pk)
        self.assertTrue(event.has_patronage_granted())
