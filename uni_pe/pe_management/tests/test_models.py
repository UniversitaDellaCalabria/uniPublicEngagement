from django.utils import timezone

from organizational_area.models import OrganizationalStructureOfficeEmployeeFilter
from pe_management.models import (
    PublicEngagementAnnualMonitoring,
    PublicEngagementEventPromoChannel,
    PublicEngagementEventPromoChannelContact,
)

from .base import PEBaseTestCase, days, known_bug


class AnnualMonitoringTest(PEBaseTestCase):
    def test_year_is_active(self):
        self.assertTrue(
            PublicEngagementAnnualMonitoring.year_is_active(timezone.now().year)
        )

    def test_year_without_monitoring_is_not_active(self):
        self.assertFalse(PublicEngagementAnnualMonitoring.year_is_active(1990))

    def test_disabled_year_is_not_active(self):
        year = timezone.now().year
        PublicEngagementAnnualMonitoring.objects.filter(year=year).update(
            is_active=False
        )
        self.assertFalse(PublicEngagementAnnualMonitoring.year_is_active(year))
        self.assertNotIn(year, PublicEngagementAnnualMonitoring.get_active_years())

    def test_expired_window_is_not_active(self):
        year = timezone.now().year
        PublicEngagementAnnualMonitoring.objects.filter(year=year).update(
            end=timezone.now() - days(1)
        )
        self.assertFalse(PublicEngagementAnnualMonitoring.year_is_active(year))


class EventStateUserTest(PEBaseTestCase):
    def test_new_event_is_editable_by_user(self):
        self.assertTrue(self.make_event().is_editable_by_user())

    def test_not_editable_when_sent_to_evaluation(self):
        self.assertFalse(self.make_event(to_evaluate=True).is_editable_by_user())

    def test_not_editable_when_created_by_manager(self):
        self.assertFalse(self.make_event(created_by_manager=True).is_editable_by_user())

    def test_not_editable_when_disabled(self):
        self.assertFalse(self.make_event(is_active=False).is_editable_by_user())

    def test_not_editable_when_year_closed(self):
        event = self.make_event()
        PublicEngagementAnnualMonitoring.objects.update(is_active=False)
        self.assertFalse(event.is_editable_by_user())

    def test_request_evaluation_requires_data(self):
        event = self.make_event()
        self.assertFalse(event.is_ready_for_request_evaluation())
        self.make_data(event)
        self.assertTrue(event.is_ready_for_request_evaluation())

    def test_request_evaluation_of_past_event_requires_report(self):
        event = self.make_past_event()
        self.make_data(event)
        self.assertFalse(event.is_ready_for_request_evaluation())
        self.make_report(event)
        self.assertTrue(event.is_ready_for_request_evaluation())

    def test_request_evaluation_not_twice(self):
        event = self.make_event(to_evaluate=True)
        self.make_data(event)
        self.assertFalse(event.is_ready_for_request_evaluation())


class EventReportEditableTest(PEBaseTestCase):
    def test_missing_data(self):
        editable, _ = self.make_past_event().has_report_editable()
        self.assertFalse(editable)

    def test_not_over(self):
        event = self.make_event()
        self.make_data(event)
        editable, _ = event.has_report_editable()
        self.assertFalse(editable)

    def test_over_with_data(self):
        event = self.make_past_event()
        self.make_data(event)
        editable, _ = event.has_report_editable()
        self.assertTrue(editable)

    def test_rejected(self):
        event = self.make_approved_event(past=True)
        event.operator_evaluation_success = False
        event.save()
        editable, _ = event.has_report_editable()
        self.assertFalse(editable)

    def test_report_edited_by_operator(self):
        event = self.make_past_event()
        self.make_data(event)
        self.make_report(event, edited_by_operator=True)
        editable, _ = event.has_report_editable()
        self.assertFalse(editable)

    def test_operator_needs_approval(self):
        event = self.make_past_event()
        self.make_data(event)
        self.assertFalse(event.has_report_editable_by_operator()[0])
        approved = self.make_approved_event(past=True)
        self.assertTrue(approved.has_report_editable_by_operator()[0])

    def test_manager_on_own_event(self):
        event = self.make_past_event(created_by_manager=True)
        self.make_data(event)
        self.assertTrue(event.has_report_editable_by_manager()[0])


class EventStateOperatorTest(PEBaseTestCase):
    def test_can_be_handled_for_evaluation(self):
        event = self.make_event(to_evaluate=True)
        self.assertTrue(event.can_be_handled_for_evaluation())
        event.operator_taken_date = timezone.now()
        self.assertFalse(event.can_be_handled_for_evaluation())

    def test_not_handled_if_not_requested(self):
        self.assertFalse(self.make_event().can_be_handled_for_evaluation())

    def test_is_ready_for_evaluation(self):
        event = self.make_event(to_evaluate=True, operator_taken_date=timezone.now())
        self.assertFalse(event.is_ready_for_evaluation())  # senza dati
        self.make_data(event)
        self.assertTrue(event.is_ready_for_evaluation())

    def test_evaluation_can_be_reviewed(self):
        event = self.make_approved_event()
        self.assertTrue(event.evaluation_can_be_reviewed())
        event.patronage_operator_taken_date = timezone.now()
        self.assertFalse(event.evaluation_can_be_reviewed())

    def test_rejected_and_approved_flags(self):
        event = self.make_approved_event()
        self.assertTrue(event.has_been_approved())
        self.assertFalse(event.has_been_rejected())
        event.operator_evaluation_success = False
        self.assertTrue(event.has_been_rejected())
        self.assertFalse(event.has_been_approved())


class EventStatePatronageTest(PEBaseTestCase):
    def make_patronage_event(self):
        event = self.make_approved_event()
        event.data.patronage_requested = True
        event.data.save()
        event.data.promo_tool.add(self.promo_tool)
        return event

    def test_can_be_handled_for_patronage(self):
        self.assertTrue(self.make_patronage_event().can_be_handled_for_patronage())

    def test_patronage_not_requested(self):
        self.assertFalse(self.make_approved_event().can_be_handled_for_patronage())

    def test_patronage_started_event(self):
        event = self.make_patronage_event()
        event.start = timezone.now() - days(1)
        self.assertFalse(event.can_be_handled_for_patronage())

    def test_patronage_check_lifecycle(self):
        event = self.make_patronage_event()
        self.assertFalse(event.is_ready_for_patronage_check())
        event.patronage_operator_taken_date = timezone.now()
        self.assertTrue(event.is_ready_for_patronage_check())
        event.patronage_granted_date = timezone.now()
        self.assertFalse(event.is_ready_for_patronage_check())
        self.assertTrue(event.patronage_can_be_reviewed())

    @known_bug(
        "Dopo la riapertura della valutazione (operator_evaluation_date=None) "
        "operator_evaluation_success resta True e l'evento risulta ancora "
        "prendibile in carico dal patrocinio."
    )
    def test_reopened_evaluation_blocks_patronage(self):
        event = self.make_patronage_event()
        event.operator_evaluation_date = None  # come fa event_reopen_evaluation
        self.assertFalse(event.can_be_handled_for_patronage())


class EventStateManagerTest(PEBaseTestCase):
    def test_manager_event_always_editable(self):
        self.assertTrue(self.make_event(created_by_manager=True).is_editable_by_manager())

    def test_not_approved_not_editable(self):
        event = self.make_event()
        self.make_data(event)
        self.assertFalse(event.is_editable_by_manager())

    def test_approved_editable(self):
        self.assertTrue(self.make_approved_event().is_editable_by_manager())

    def test_pending_patronage_not_editable(self):
        event = self.make_approved_event()
        event.data.patronage_requested = True
        event.data.save()
        event.patronage_operator_taken_date = timezone.now()
        self.assertFalse(event.is_editable_by_manager())


class CheckUserFiltersTest(PEBaseTestCase):
    def test_user_without_filters(self):
        event = self.make_event()
        self.make_data(event)
        self.assertTrue(event.check_user_filters(self.operator))

    def test_matching_event_type_filter(self):
        event = self.make_event()
        self.make_data(event)
        OrganizationalStructureOfficeEmployeeFilter.objects.create(
            office_employee=self.operator_employee, event_type=self.event_type
        )
        self.assertTrue(event.check_user_filters(self.operator))

    def test_non_matching_filter(self):
        event = self.make_event()
        self.make_data(event)
        OrganizationalStructureOfficeEmployeeFilter.objects.create(
            office_employee=self.operator_employee, event_type=self.event_type_2
        )
        self.assertFalse(event.check_user_filters(self.operator))

    def test_matching_strategic_action_filter(self):
        event = self.make_event()
        self.make_data(event, strategic_action=self.strategic_action)
        OrganizationalStructureOfficeEmployeeFilter.objects.create(
            office_employee=self.operator_employee,
            event_strategic_action=self.strategic_action,
        )
        self.assertTrue(event.check_user_filters(self.operator))

    @known_bug(
        "check_user_filters accede a self.data senza getattr: su un evento "
        "senza dati solleva RelatedObjectDoesNotExist invece di restituire False."
    )
    def test_event_without_data(self):
        event = self.make_event()
        self.assertFalse(event.check_user_filters(self.operator))


class PromoChannelTest(PEBaseTestCase):
    def test_global_channel_contacts(self):
        self.assertEqual(
            list(self.promo_channel.get_contacts(structure=self.structure)),
            ["comunicazione@testserver"],
        )

    def test_local_channel_filters_by_structure(self):
        channel = PublicEngagementEventPromoChannel.objects.create(
            description="Locale", is_global=False
        )
        PublicEngagementEventPromoChannelContact.objects.create(
            promo_channel=channel, email="a@testserver", structure=self.structure
        )
        PublicEngagementEventPromoChannelContact.objects.create(
            promo_channel=channel, email="b@testserver", structure=self.structure_b
        )
        self.assertEqual(
            list(channel.get_contacts(structure=self.structure)), ["a@testserver"]
        )

    def test_inactive_contacts_excluded(self):
        PublicEngagementEventPromoChannelContact.objects.update(is_active=False)
        self.assertEqual(list(self.promo_channel.get_contacts()), [])
