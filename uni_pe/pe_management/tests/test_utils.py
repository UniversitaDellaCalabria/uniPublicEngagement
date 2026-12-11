import csv
import io

from django.core import mail
from django.utils.encoding import force_str

from organizational_area.models import OrganizationalStructureOfficeEmployeeFilter
from pe_management.models import PublicEngagementEvent, PublicEngagementEventData
from pe_management.utils import (
    _get_data,
    _get_header,
    export_csv,
    export_xlsx,
    get_user_filter_queryset,
    send_email_to_event_referents,
    send_email_to_managers,
    send_email_to_operators,
    user_is_manager,
    user_is_operator,
    user_is_patronage_operator,
)

from .base import PEBaseTestCase, known_bug


class RolesTest(PEBaseTestCase):
    def test_operator(self):
        self.assertTrue(user_is_operator(self.operator, structure=self.structure))
        self.assertFalse(user_is_operator(self.operator, structure=self.structure_b))
        self.assertFalse(user_is_operator(self.referent))

    def test_patronage_operator(self):
        self.assertTrue(
            user_is_patronage_operator(self.patronage_operator, structure=self.structure)
        )
        self.assertFalse(user_is_patronage_operator(self.operator))

    def test_manager(self):
        self.assertTrue(user_is_manager(self.manager))
        self.assertFalse(user_is_manager(self.operator))

    def test_inactive_office(self):
        self.operator_office.is_active = False
        self.operator_office.save()
        self.assertFalse(user_is_operator(self.operator, structure=self.structure))


class EmailTest(PEBaseTestCase):
    def test_referents_email_deduplicated(self):
        event = self.make_event(created_by=self.referent)
        send_email_to_event_referents(event, "oggetto", "corpo")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.referent.email])

    def test_referents_email_with_delegate(self):
        event = self.make_event(created_by=self.delegate)
        send_email_to_event_referents(event, "oggetto", "corpo")
        self.assertEqual(
            sorted(mail.outbox[0].to), sorted([self.referent.email, self.delegate.email])
        )

    @known_bug(
        "created_by è nullable (on_delete=SET_NULL): se l'utente compilatore "
        "viene eliminato, send_email_to_event_referents solleva AttributeError."
    )
    def test_referents_email_without_creator(self):
        event = self.make_event(created_by=None)
        send_email_to_event_referents(event, "oggetto", "corpo")
        self.assertEqual(mail.outbox[0].to, [self.referent.email])

    def test_operators_email(self):
        send_email_to_operators(self.structure, "oggetto", "corpo")
        self.assertEqual(list(mail.outbox[0].to), [self.operator.email])

    def test_managers_alias(self):
        send_email_to_managers("oggetto", "corpo")
        self.assertEqual(mail.outbox[0].to, ["managers@testserver"])

    def test_managers_without_alias(self):
        send_email_to_managers("oggetto", "corpo", to_alias=False)
        self.assertEqual(list(mail.outbox[0].to), [self.manager.email])


class ExportTest(PEBaseTestCase):
    def setUp(self):
        self.event = self.make_approved_event(past=True)
        data = self.event.data
        data.organizing_subject = "Altro"
        data.other_organizing_subject = "Ente esterno X"
        data.save()
        data.promo_channel.add(self.promo_channel)
        self.make_report(self.event)

    def _row_dict(self):
        events = PublicEngagementEvent.objects.filter(pk=self.event.pk)
        header = _get_header()
        row = _get_data(events)[0]
        return header, row

    def test_header_and_row_same_length(self):
        header, row = self._row_dict()
        self.assertEqual(len(header), len(row))

    @known_bug(
        "In _get_data le colonne 'promo_channel' e 'other_organizing_subject' "
        "sono invertite rispetto a _get_header: nell'export i valori finiscono "
        "sotto l'intestazione sbagliata."
    )
    def test_columns_aligned_with_header(self):
        header, row = self._row_dict()
        field = PublicEngagementEventData._meta.get_field
        col_other = header.index(force_str(field("other_organizing_subject").verbose_name))
        col_channel = header.index(force_str(field("promo_channel").verbose_name))
        self.assertEqual(row[col_other], "Ente esterno X")
        self.assertEqual(row[col_channel], self.promo_channel.description)

    def test_export_csv(self):
        response = export_csv(PublicEngagementEvent.objects.all(), "export")
        self.assertEqual(response["Content-Type"], "text/csv")
        rows = list(csv.reader(io.StringIO(response.content.decode())))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], str(self.event.pk))

    def test_export_xlsx(self):
        response = export_xlsx(PublicEngagementEvent.objects.all(), "export")
        self.assertIn("spreadsheetml", response["Content-Type"])
        self.assertTrue(response.content.startswith(b"PK"))

    def test_export_event_without_data(self):
        self.make_event()
        response = export_csv(PublicEngagementEvent.objects.all(), "export")
        self.assertEqual(response.status_code, 200)


class UserFilterQuerysetTest(PEBaseTestCase):
    def test_no_filters_returns_everything(self):
        e1 = self.make_event()
        q = get_user_filter_queryset(self.operator)
        self.assertIn(e1, PublicEngagementEvent.objects.filter(q))

    def test_event_type_filter(self):
        e1 = self.make_event()
        self.make_data(e1, event_type=self.event_type)
        e2 = self.make_event()
        self.make_data(e2, event_type=self.event_type_2)
        e3 = self.make_event()  # senza dati
        OrganizationalStructureOfficeEmployeeFilter.objects.create(
            office_employee=self.operator_employee, event_type=self.event_type
        )
        qs = PublicEngagementEvent.objects.filter(get_user_filter_queryset(self.operator))
        self.assertEqual(list(qs), [e1])
        self.assertNotIn(e3, qs)
