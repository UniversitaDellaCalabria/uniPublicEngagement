import datetime

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from pe_management.forms import (
    PublicEngagementEventDataForm,
    PublicEngagementEventEvaluationForm,
    PublicEngagementEventForm,
    PublicEngagementEventReportForm,
)

from .base import PEBaseTestCase, days, known_bug


class EventFormTest(PEBaseTestCase):
    def test_valid(self):
        start = timezone.now() + days(5)
        form = PublicEngagementEventForm(
            data=self.event_form_payload(start, start + days(1))
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_start_after_end(self):
        start = timezone.now() + days(5)
        form = PublicEngagementEventForm(
            data=self.event_form_payload(start, start - days(1))
        )
        self.assertFalse(form.is_valid())
        self.assertIn("start", form.errors)
        self.assertIn("end", form.errors)

    def test_year_not_monitored(self):
        start = timezone.make_aware(datetime.datetime(2019, 6, 1, 10, 0))
        form = PublicEngagementEventForm(
            data=self.event_form_payload(start, start + days(1))
        )
        self.assertFalse(form.is_valid())
        self.assertIn("start", form.errors)

    def test_end_in_future_with_report(self):
        event = self.make_past_event()
        self.make_data(event)
        self.make_report(event)
        start = timezone.now() + days(5)
        form = PublicEngagementEventForm(
            instance=event, data=self.event_form_payload(start, start + days(1))
        )
        self.assertFalse(form.is_valid())
        self.assertIn("end", form.errors)

    def test_started_event_with_promo_data(self):
        event = self.make_event()
        self.make_data(event, promo_tools=[self.promo_tool], patronage_requested=True)
        start = timezone.now() - days(1)
        form = PublicEngagementEventForm(
            instance=event, data=self.event_form_payload(start, start + days(2))
        )
        self.assertFalse(form.is_valid())
        self.assertIn("start", form.errors)

    @known_bug(
        "Con un anno di monitoraggio disattivato (is_active=False) ma ancora "
        "nella finestra temporale, il form accetta la data: clean() non filtra "
        "su is_active (a differenza di year_is_active)."
    )
    def test_disabled_year_rejected(self):
        from pe_management.models import PublicEngagementAnnualMonitoring

        start = timezone.now() + days(5)
        PublicEngagementAnnualMonitoring.objects.filter(year=start.year).update(
            is_active=False
        )
        form = PublicEngagementEventForm(
            data=self.event_form_payload(start, start + days(1))
        )
        self.assertFalse(form.is_valid())

    @known_bug(
        "__init__ legge data['start_date'] ecc. senza controllo: un POST "
        "incompleto solleva KeyError (errore 500) invece di invalidare il form."
    )
    def test_missing_date_fields(self):
        form = PublicEngagementEventForm(data={"title": "x"})
        self.assertFalse(form.is_valid())

    @known_bug(
        "clean() confronta start <= now senza verificare che start sia valido: "
        "con data non valida su evento con dati solleva TypeError."
    )
    def test_invalid_start_on_event_with_data(self):
        event = self.make_event()
        self.make_data(event)
        payload = self.event_form_payload(event.start, event.end)
        payload["start_date"] = "non-una-data"
        form = PublicEngagementEventForm(instance=event, data=payload)
        self.assertFalse(form.is_valid())


class EventDataFormTest(PEBaseTestCase):
    def test_valid(self):
        event = self.make_event()
        form = PublicEngagementEventDataForm(
            data=self.data_form_payload(), event=event, by_user=True
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_patronage_requires_promo_tool(self):
        event = self.make_event()
        form = PublicEngagementEventDataForm(
            data=self.data_form_payload(patronage_requested="on"),
            event=event,
            by_user=True,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("promo_tool", form.errors)

    def test_promo_channel_requires_poster(self):
        event = self.make_event()
        form = PublicEngagementEventDataForm(
            data=self.data_form_payload(promo_channel=[self.promo_channel.pk]),
            event=event,
            by_user=True,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("poster", form.errors)

    def test_promo_channel_with_poster(self):
        event = self.make_event()
        poster = SimpleUploadedFile(
            "locandina.pdf", b"%PDF-1.4 test", content_type="application/pdf"
        )
        form = PublicEngagementEventDataForm(
            data=self.data_form_payload(promo_channel=[self.promo_channel.pk]),
            files={"poster": poster},
            event=event,
            by_user=True,
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_poster_wrong_type(self):
        event = self.make_event()
        poster = SimpleUploadedFile(
            "script.sh", b"#!/bin/sh", content_type="application/x-sh"
        )
        form = PublicEngagementEventDataForm(
            data=self.data_form_payload(),
            files={"poster": poster},
            event=event,
            by_user=True,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("poster", form.errors)

    def test_other_organizing_subject_required(self):
        event = self.make_event()
        form = PublicEngagementEventDataForm(
            data=self.data_form_payload(organizing_subject="Altro"),
            event=event,
            by_user=True,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("other_organizing_subject", form.errors)

    def test_promo_fields_hidden_for_started_event(self):
        event = self.make_past_event()
        form = PublicEngagementEventDataForm(event=event, by_user=True)
        for field in ("promo_channel", "patronage_requested", "promo_tool"):
            self.assertNotIn(field, form.fields)

    def test_promo_channel_locked_after_approval(self):
        event = self.make_approved_event()
        form = PublicEngagementEventDataForm(instance=event.data, event=event)
        self.assertNotIn("promo_channel", form.fields)


class EventReportFormTest(PEBaseTestCase):
    def test_valid(self):
        form = PublicEngagementEventReportForm(data=self.report_form_payload())
        self.assertTrue(form.is_valid(), form.errors)

    def test_negative_budget(self):
        form = PublicEngagementEventReportForm(
            data=self.report_form_payload(budget="-1")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("budget", form.errors)

    def test_non_numeric_budget(self):
        form = PublicEngagementEventReportForm(
            data=self.report_form_payload(budget="mille")
        )
        self.assertFalse(form.is_valid())

    def test_zero_participants(self):
        form = PublicEngagementEventReportForm(
            data=self.report_form_payload(participants="0")
        )
        self.assertFalse(form.is_valid())
        self.assertIn("participants", form.errors)

    def test_non_numeric_participants(self):
        form = PublicEngagementEventReportForm(
            data=self.report_form_payload(participants="tanti")
        )
        self.assertFalse(form.is_valid())

    @known_bug(
        "clean_budget usa float(): valori come 'nan' o 'inf' passano la "
        "validazione e vengono salvati come budget."
    )
    def test_nan_budget(self):
        for value in ("nan", "inf"):
            form = PublicEngagementEventReportForm(
                data=self.report_form_payload(budget=value)
            )
            self.assertFalse(form.is_valid(), value)


class EvaluationFormTest(PEBaseTestCase):
    def test_negative_requires_notes(self):
        form = PublicEngagementEventEvaluationForm(data={"success": "False"})
        self.assertFalse(form.is_valid())
        self.assertIn("notes", form.errors)

    def test_negative_with_notes(self):
        form = PublicEngagementEventEvaluationForm(
            data={"success": "False", "notes": "Motivo"}
        )
        self.assertTrue(form.is_valid())

    def test_positive(self):
        form = PublicEngagementEventEvaluationForm(data={"success": "True"})
        self.assertTrue(form.is_valid())
