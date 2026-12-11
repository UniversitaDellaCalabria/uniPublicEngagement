from unittest import mock

from django.contrib.admin.models import LogEntry
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from pe_management.models import PublicEngagementEvent, PublicEngagementEventReport

from .base import PEBaseTestCase, days, known_bug


def _api_response(status_code=200, payload=None):
    response = mock.Mock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


class UserAccessTest(PEBaseTestCase):
    def test_login_required(self):
        response = self.client.get(reverse("pe_management:user_events"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_events_require_employee_id(self):
        self.login(self.no_employee)
        response = self.client.get(reverse("pe_management:user_events"))
        self.assertRedirects(
            response, reverse("template:dashboard"), fetch_redirect_response=False
        )

    def test_other_user_cannot_see_event(self):
        event = self.make_event()
        self.login(self.other_user)
        response = self.client.get(
            reverse("pe_management:user_event", kwargs={"event_id": event.pk})
        )
        self.assertRedirects(
            response,
            reverse("pe_management:user_events"),
            fetch_redirect_response=False,
        )

    def test_delegate_can_see_event(self):
        event = self.make_event(created_by=self.delegate)
        self.login(self.delegate)
        response = self.client.get(
            reverse("pe_management:user_event", kwargs={"event_id": event.pk})
        )
        self.assertEqual(response.status_code, 200)

    def test_unknown_event_404(self):
        self.login(self.referent)
        response = self.client.get(
            reverse("pe_management:user_event", kwargs={"event_id": 99999})
        )
        self.assertEqual(response.status_code, 404)


class NewEventTest(PEBaseTestCase):
    def test_choose_self_as_referent(self):
        self.login(self.referent)
        payload = {
            "results": {
                "ID": "111111",
                "Name": "Referente",
                "Surname": "Test",
                "Taxpayer_ID": "RFRTST",
                "Email": ["referente@testserver"],
                "Gender": "female",
            }
        }
        with mock.patch(
            "pe_management.views.user.requests.get",
            return_value=_api_response(200, payload),
        ) as get:
            response = self.client.post(
                reverse("pe_management:user_new_event_choose_referent"),
                {"user_is_referent": "true"},
            )
        get.assert_called_once()
        self.assertRedirects(
            response,
            reverse("pe_management:user_new_event_basic_info"),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session["referent"], self.referent.pk)
        self.referent.refresh_from_db()
        self.assertEqual(self.referent.gender, "female")

    def test_choose_self_without_employee_id(self):
        self.login(self.no_employee)
        response = self.client.post(
            reverse("pe_management:user_new_event_choose_referent"),
            {"user_is_referent": "true"},
        )
        self.assertRedirects(
            response,
            reverse("pe_management:user_new_event_choose_referent"),
            fetch_redirect_response=False,
        )
        self.assertNotIn("referent", self.client.session)

    def test_addressbook_error(self):
        self.login(self.referent)
        with mock.patch(
            "pe_management.views.user.requests.get",
            return_value=_api_response(500),
        ):
            response = self.client.post(
                reverse("pe_management:user_new_event_choose_referent"),
                {"user_is_referent": "true"},
            )
        self.assertNotIn("referent", self.client.session)
        self.assertEqual(response.status_code, 302)

    @known_bug(
        "new_event_choose_referent legge request.POST['user_is_referent'] "
        "senza default: un POST senza il campo genera un errore 500."
    )
    def test_choose_referent_missing_field(self):
        self.login(self.referent)
        self.client.raise_request_exception = False
        response = self.client.post(
            reverse("pe_management:user_new_event_choose_referent"), {}
        )
        self.assertLess(response.status_code, 500)

    def test_basic_info_requires_referent_in_session(self):
        self.login(self.referent)
        response = self.client.get(reverse("pe_management:user_new_event_basic_info"))
        self.assertRedirects(
            response,
            reverse("pe_management:user_new_event_choose_referent"),
            fetch_redirect_response=False,
        )

    def test_basic_info_creates_event(self):
        self.login(self.delegate)
        session = self.client.session
        session["referent"] = self.referent.pk
        session.save()
        start = timezone.now() + days(5)
        response = self.client.post(
            reverse("pe_management:user_new_event_basic_info"),
            self.event_form_payload(start, start + days(1), title="Creato"),
        )
        event = PublicEngagementEvent.objects.get(title="Creato")
        self.assertRedirects(
            response,
            reverse("pe_management:user_event", kwargs={"event_id": event.pk}),
            fetch_redirect_response=False,
        )
        self.assertEqual(event.referent, self.referent)
        self.assertEqual(event.created_by, self.delegate)
        self.assertNotIn("referent", self.client.session)


class EventDataViewTest(PEBaseTestCase):
    def test_insert_data(self):
        event = self.make_event()
        self.login(self.referent)
        response = self.client.post(
            reverse("pe_management:user_event_data", kwargs={"event_id": event.pk}),
            self.data_form_payload(),
        )
        self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        self.assertEqual(event.data.created_by, self.referent)
        self.assertEqual(list(event.data.recipient.all()), [self.recipient])

    def test_data_not_editable_after_evaluation_request(self):
        event = self.make_event(to_evaluate=True)
        self.make_data(event)
        self.login(self.referent)
        response = self.client.post(
            reverse("pe_management:user_event_data", kwargs={"event_id": event.pk}),
            self.data_form_payload(description="Modificata"),
        )
        self.assertEqual(response.status_code, 302)
        event.data.refresh_from_db()
        self.assertEqual(event.data.description, "Descrizione")


class EventStructuresViewTest(PEBaseTestCase):
    def test_add_structure(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse("pe_management:user_event_structures", kwargs={"event_id": event.pk}),
            {"structure": self.structure_b.pk},
        )
        self.assertIn(self.structure_b, event.data.involved_structure.all())

    def test_cannot_add_own_structure(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse("pe_management:user_event_structures", kwargs={"event_id": event.pk}),
            {"structure": self.structure.pk},
        )
        self.assertFalse(event.data.involved_structure.exists())

    @known_bug(
        "event_structures: se l'id struttura non esiste (o è disattivata) "
        "structure è None e structure.pk solleva AttributeError (errore 500)."
    )
    def test_add_unknown_structure(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        self.client.raise_request_exception = False
        response = self.client.post(
            reverse("pe_management:user_event_structures", kwargs={"event_id": event.pk}),
            {"structure": 99999},
        )
        self.assertLess(response.status_code, 500)

    def test_remove_structure(self):
        event = self.make_event()
        data = self.make_data(event)
        data.involved_structure.add(self.structure_b)
        self.login(self.referent)
        self.client.post(
            reverse(
                "pe_management:user_event_structures_delete",
                kwargs={"event_id": event.pk, "structure_id": self.structure_b.pk},
            )
        )
        self.assertFalse(data.involved_structure.exists())


class EventReportViewTest(PEBaseTestCase):
    def test_insert_report(self):
        event = self.make_past_event()
        self.make_data(event)
        self.login(self.referent)
        response = self.client.post(
            reverse("pe_management:user_event_report", kwargs={"event_id": event.pk}),
            self.report_form_payload(),
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(PublicEngagementEventReport.objects.filter(event=event).exists())

    def test_report_not_allowed_before_end(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse("pe_management:user_event_report", kwargs={"event_id": event.pk}),
            self.report_form_payload(),
        )
        self.assertFalse(PublicEngagementEventReport.objects.filter(event=event).exists())

    @known_bug(
        "event_report (utente): il messaggio di log è invertito, al primo "
        "inserimento registra 'caricati' solo se il report esisteva già e "
        "'modificati' quando viene creato."
    )
    def test_log_message_on_first_insert(self):
        event = self.make_past_event()
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse("pe_management:user_event_report", kwargs={"event_id": event.pk}),
            self.report_form_payload(),
        )
        log = LogEntry.objects.filter(object_id=event.pk).latest("action_time")
        self.assertNotIn("modificati", log.change_message)


class EvaluationRequestTest(PEBaseTestCase):
    def test_request_evaluation(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse(
                "pe_management:user_event_request_evaluation",
                kwargs={"event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertTrue(event.to_evaluate)
        self.assertEqual(event.evaluation_request_by, self.referent)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.operator.email, mail.outbox[0].to)

    def test_request_evaluation_without_data(self):
        event = self.make_event()
        self.login(self.referent)
        self.client.post(
            reverse(
                "pe_management:user_event_request_evaluation",
                kwargs={"event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertFalse(event.to_evaluate)

    def test_request_evaluation_requires_post(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        response = self.client.get(
            reverse(
                "pe_management:user_event_request_evaluation",
                kwargs={"event_id": event.pk},
            )
        )
        self.assertEqual(response.status_code, 405)

    def test_request_evaluation_clears_promo_on_started_event(self):
        event = self.make_event(start_in_days=-1, duration_days=3)
        self.make_data(
            event,
            promo_channels=[self.promo_channel],
            promo_tools=[self.promo_tool],
            patronage_requested=True,
        )
        self.login(self.referent)
        self.client.post(
            reverse(
                "pe_management:user_event_request_evaluation",
                kwargs={"event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertTrue(event.to_evaluate)
        self.assertFalse(event.data.patronage_requested)
        self.assertFalse(event.data.promo_channel.exists())
        self.assertFalse(event.data.promo_tool.exists())

    def test_cancel_request(self):
        event = self.make_event(to_evaluate=True)
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse(
                "pe_management:user_event_request_evaluation_cancel",
                kwargs={"event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertFalse(event.to_evaluate)

    def test_cannot_cancel_after_taken(self):
        event = self.make_event(to_evaluate=True, operator_taken_date=timezone.now())
        self.make_data(event)
        self.login(self.referent)
        self.client.post(
            reverse(
                "pe_management:user_event_request_evaluation_cancel",
                kwargs={"event_id": event.pk},
            )
        )
        event.refresh_from_db()
        self.assertTrue(event.to_evaluate)


class EventDeleteCloneTest(PEBaseTestCase):
    def test_delete_draft(self):
        event = self.make_event()
        self.login(self.referent)
        self.client.post(
            reverse("pe_management:user_event_delete", kwargs={"event_id": event.pk})
        )
        self.assertFalse(PublicEngagementEvent.objects.filter(pk=event.pk).exists())

    def test_cannot_delete_sent_event(self):
        event = self.make_event(to_evaluate=True)
        self.login(self.referent)
        self.client.post(
            reverse("pe_management:user_event_delete", kwargs={"event_id": event.pk})
        )
        self.assertTrue(PublicEngagementEvent.objects.filter(pk=event.pk).exists())

    def test_other_user_cannot_delete(self):
        event = self.make_event()
        self.login(self.other_user)
        self.client.post(
            reverse("pe_management:user_event_delete", kwargs={"event_id": event.pk})
        )
        self.assertTrue(PublicEngagementEvent.objects.filter(pk=event.pk).exists())

    def test_clone(self):
        event = self.make_event()
        self.make_data(event, promo_tools=[self.promo_tool])
        self.login(self.referent)
        self.client.get(
            reverse("pe_management:user_event_clone", kwargs={"event_id": event.pk})
        )
        self.assertEqual(PublicEngagementEvent.objects.count(), 2)
        clone = PublicEngagementEvent.objects.exclude(pk=event.pk).get()
        self.assertEqual(clone.title, event.title)
        self.assertFalse(clone.to_evaluate)
        self.assertEqual(list(clone.data.recipient.all()), [self.recipient])

    @known_bug(
        "event_clone non copia involved_structure (le altre M2M sì): le "
        "strutture coinvolte vanno perse nella copia."
    )
    def test_clone_copies_involved_structures(self):
        event = self.make_event()
        data = self.make_data(event)
        data.involved_structure.add(self.structure_b)
        self.login(self.referent)
        self.client.get(
            reverse("pe_management:user_event_clone", kwargs={"event_id": event.pk})
        )
        clone = PublicEngagementEvent.objects.exclude(pk=event.pk).get()
        self.assertEqual(list(clone.data.involved_structure.all()), [self.structure_b])

    @known_bug(
        "event_clone presuppone che l'evento abbia i dati: clonare un evento "
        "senza dati genera RelatedObjectDoesNotExist (errore 500) e lascia "
        "nel DB un evento orfano già creato."
    )
    def test_clone_event_without_data(self):
        event = self.make_event()
        self.login(self.referent)
        self.client.raise_request_exception = False
        response = self.client.get(
            reverse("pe_management:user_event_clone", kwargs={"event_id": event.pk})
        )
        self.assertLess(response.status_code, 500)

    @known_bug(
        "event_clone modifica dati via GET (link nel template), senza "
        "require_POST: vulnerabile a CSRF e a prefetch dei browser."
    )
    def test_clone_requires_post(self):
        event = self.make_event()
        self.make_data(event)
        self.login(self.referent)
        response = self.client.get(
            reverse("pe_management:user_event_clone", kwargs={"event_id": event.pk})
        )
        self.assertEqual(response.status_code, 405)
