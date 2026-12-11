"""
Fixture comuni alla test suite di pe_management.

Convenzione per i bug: i test che documentano un bug noto sono
decorati con ``@known_bug("descrizione")``. Il test verifica il
comportamento *corretto*, quindi oggi fallisce ed è segnato come
"expected failure". Quando il bug viene corretto il test diventa
"unexpected success": a quel punto va rimosso il decoratore.

Per vedere il traceback reale dei bug:
    PE_SHOW_BUGS=1 python manage.py test --settings=uni_pe.settings_test
"""
import datetime
import os
import unittest

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from organizational_area.models import (
    OrganizationalStructure,
    OrganizationalStructureOffice,
    OrganizationalStructureOfficeEmployee,
)
from pe_management.models import (
    PublicEngagementAnnualMonitoring,
    PublicEngagementEvent,
    PublicEngagementEventCollaboratorType,
    PublicEngagementEventData,
    PublicEngagementEventMethodOfExecution,
    PublicEngagementEventPromoChannel,
    PublicEngagementEventPromoChannelContact,
    PublicEngagementEventPromoTool,
    PublicEngagementEventRecipient,
    PublicEngagementEventReport,
    PublicEngagementEventScientificArea,
    PublicEngagementEventTarget,
    PublicEngagementEventType,
    PublicEngagementStrategicAction,
)
from pe_management.settings import MANAGER_OFFICE, OPERATOR_OFFICE, PATRONAGE_OFFICE

User = get_user_model()
PASSWORD = "Password-di-test-123"


def known_bug(reason):
    """Marca un test che documenta un bug ancora presente."""

    def decorator(func):
        func.__doc__ = f"[BUG] {reason}"
        # PE_SHOW_BUGS=1 mostra i fallimenti reali (con traceback)
        if os.environ.get("PE_SHOW_BUGS"):
            return func
        return unittest.expectedFailure(func)

    return decorator


def days(n):
    return datetime.timedelta(days=n)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class PEBaseTestCase(TestCase):
    """Organigramma, utenti, anagrafiche e anni di monitoraggio."""

    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        # anni di monitoraggio attivi: precedente, corrente e successivo,
        # così gli eventi a cavallo d'anno restano gestibili
        for year in (now.year - 1, now.year, now.year + 1):
            PublicEngagementAnnualMonitoring.objects.create(
                year=year, start=now - days(60), end=now + days(60), is_active=True
            )

        # strutture
        cls.structure = OrganizationalStructure.objects.create(
            name="Dipartimento A", slug="dip-a", unique_code="A"
        )
        cls.structure_b = OrganizationalStructure.objects.create(
            name="Dipartimento B", slug="dip-b", unique_code="B"
        )

        # uffici
        cls.operator_office = OrganizationalStructureOffice.objects.create(
            name="Operatori", slug=OPERATOR_OFFICE, organizational_structure=cls.structure
        )
        cls.operator_office_b = OrganizationalStructureOffice.objects.create(
            name="Operatori B",
            slug=OPERATOR_OFFICE,
            organizational_structure=cls.structure_b,
        )
        cls.patronage_office = OrganizationalStructureOffice.objects.create(
            name="Patrocinio",
            slug=PATRONAGE_OFFICE,
            organizational_structure=cls.structure,
        )
        cls.manager_office = OrganizationalStructureOffice.objects.create(
            name="Manager", slug=MANAGER_OFFICE, organizational_structure=cls.structure
        )

        # utenti
        cls.referent = cls.make_user("referente", identificativo_dipendente="111111")
        cls.delegate = cls.make_user("delegato", identificativo_dipendente="222222")
        cls.other_user = cls.make_user("altro", identificativo_dipendente="333333")
        cls.no_employee = cls.make_user("esterno")
        cls.operator = cls.make_user("operatore", identificativo_dipendente="444444")
        cls.operator_b = cls.make_user("operatore_b", identificativo_dipendente="555555")
        cls.patronage_operator = cls.make_user(
            "patrocinio", identificativo_dipendente="666666"
        )
        cls.manager = cls.make_user("manager", identificativo_dipendente="777777")
        cls.involved = cls.make_user("coinvolto", identificativo_dipendente="888888")

        cls.operator_employee = OrganizationalStructureOfficeEmployee.objects.create(
            employee=cls.operator, office=cls.operator_office
        )
        OrganizationalStructureOfficeEmployee.objects.create(
            employee=cls.operator_b, office=cls.operator_office_b
        )
        OrganizationalStructureOfficeEmployee.objects.create(
            employee=cls.patronage_operator, office=cls.patronage_office
        )
        cls.manager_employee = OrganizationalStructureOfficeEmployee.objects.create(
            employee=cls.manager, office=cls.manager_office
        )

        # anagrafiche
        cls.event_type = PublicEngagementEventType.objects.create(description="Conferenza")
        cls.event_type_2 = PublicEngagementEventType.objects.create(description="Mostra")
        cls.strategic_action = PublicEngagementStrategicAction.objects.create(
            description="Azione 1"
        )
        cls.method = PublicEngagementEventMethodOfExecution.objects.create(
            description="In presenza"
        )
        cls.recipient = PublicEngagementEventRecipient.objects.create(
            description="Scuole"
        )
        cls.target = PublicEngagementEventTarget.objects.create(description="SDG 4")
        cls.promo_channel = PublicEngagementEventPromoChannel.objects.create(
            description="Portale di Ateneo", is_global=True
        )
        PublicEngagementEventPromoChannelContact.objects.create(
            promo_channel=cls.promo_channel, email="comunicazione@testserver"
        )
        cls.promo_tool = PublicEngagementEventPromoTool.objects.create(
            description="Logo"
        )
        cls.scientific_area = PublicEngagementEventScientificArea.objects.create(
            description="Fisica"
        )
        cls.collaborator_type = PublicEngagementEventCollaboratorType.objects.create(
            description="Studenti"
        )

    # ------------------------------------------------------------------ helpers
    @classmethod
    def make_user(cls, username, **kwargs):
        kwargs.setdefault("email", f"{username}@testserver")
        kwargs.setdefault("first_name", username.capitalize())
        kwargs.setdefault("last_name", "Test")
        return User.objects.create_user(username=username, password=PASSWORD, **kwargs)

    def login(self, user):
        self.client.force_login(user)

    def make_event(self, start_in_days=10, duration_days=1, **kwargs):
        start = timezone.now() + days(start_in_days)
        kwargs.setdefault("title", "Evento di test")
        kwargs.setdefault("referent", self.referent)
        kwargs.setdefault("structure", self.structure)
        kwargs.setdefault("created_by", self.referent)
        return PublicEngagementEvent.objects.create(
            start=start, end=start + days(duration_days), **kwargs
        )

    def make_past_event(self, **kwargs):
        return self.make_event(start_in_days=-10, duration_days=1, **kwargs)

    def make_data(self, event, promo_channels=(), promo_tools=(), **kwargs):
        kwargs.setdefault("event_type", self.event_type)
        kwargs.setdefault("description", "Descrizione")
        kwargs.setdefault("method_of_execution", self.method)
        kwargs.setdefault("geographical_dimension", "Locale")
        kwargs.setdefault("organizing_subject", "UniCal")
        kwargs.setdefault("created_by", event.created_by)
        data = PublicEngagementEventData.objects.create(event=event, **kwargs)
        data.recipient.add(self.recipient)
        data.promo_channel.add(*promo_channels)
        data.promo_tool.add(*promo_tools)
        # invalida la cache della relazione inversa
        event.refresh_from_db()
        return data

    def make_report(self, event, **kwargs):
        kwargs.setdefault("participants", "10")
        kwargs.setdefault("budget", "0")
        report = PublicEngagementEventReport.objects.create(event=event, **kwargs)
        report.scientific_area.add(self.scientific_area)
        event.refresh_from_db()
        return report

    def make_approved_event(self, past=False, **kwargs):
        event = self.make_past_event(**kwargs) if past else self.make_event(**kwargs)
        self.make_data(event)
        now = timezone.now()
        event.to_evaluate = True
        event.evaluation_request_date = now
        event.operator_taken_date = now
        event.operator_taken_by = self.operator
        event.operator_evaluation_date = now
        event.operator_evaluation_success = True
        event.operator_evaluated_by = self.operator
        event.save()
        event.refresh_from_db()
        return event

    # payload dei form -----------------------------------------------------
    def event_form_payload(self, start, end, structure=None, title="Nuovo evento"):
        start = timezone.localtime(start)
        end = timezone.localtime(end)
        return {
            "title": title,
            "start_date": start.strftime("%Y-%m-%d"),
            "start_time": start.strftime("%H:%M"),
            "end_date": end.strftime("%Y-%m-%d"),
            "end_time": end.strftime("%H:%M"),
            "structure": (structure or self.structure).pk,
        }

    def data_form_payload(self, **overrides):
        payload = {
            "event_type": self.event_type.pk,
            "description": "Descrizione evento",
            "recipient": [self.recipient.pk],
            "method_of_execution": self.method.pk,
            "geographical_dimension": "Locale",
            "organizing_subject": "UniCal",
            "other_organizing_subject": "",
            "other_recipients": "",
            "project_full_name": "",
        }
        payload.update(overrides)
        return payload

    def report_form_payload(self, **overrides):
        payload = {
            "participants": "25",
            "budget": "100.50",
            "scientific_area": [self.scientific_area.pk],
            "notes": "",
        }
        payload.update(overrides)
        return payload
