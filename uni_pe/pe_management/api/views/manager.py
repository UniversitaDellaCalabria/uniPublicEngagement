from django.db.models import Count, Q, Avg
from django.db.models.functions import Round
from rest_framework import generics, permissions
from rest_framework.response import Response

from ...models import (
    PublicEngagementEvent,
    PublicEngagementEventData,
    PublicEngagementEventScientificArea,
    PublicEngagementEventReport
)
from ...utils import get_user_filter_queryset
from ..permissions import IsManager
from .generic import PublicEngagementEventList


class PublicEngagementEventList(PublicEngagementEventList):
    permission_classes = [permissions.IsAuthenticated, IsManager]


class PublicEngagementEventStructureCounterList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEvent.objects.filter(
            is_active=True,
            operator_evaluation_success=True,
            operator_evaluation_date__isnull=False,
            start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("structure__slug")
            .annotate(num=Count("id"))
            .order_by("-num")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventTypesList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("event_type__description")
            .annotate(num=Count("id"))
            .order_by("-num")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementMainProjectsList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            # STRATEGIC ACTION TEMPORARY MOD
            # strategic_action__isnull=False,
            # END STRATEGIC ACTION TEMPORARY MOD
            # PROJECT NAME TEMPORARY MOD
            # project_name__isnull=False,
            project_full_name__isnull=False,
            # END PROJECT NAME TEMPORARY MOD
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            # PROJECT NAME TEMPORARY MOD
            # .values("project_name__title")
            # .annotate(num=Count("id"))
            .values("project_full_name")
            .annotate(num=Count("project_full_name"))
            # END PROJECT NAME TEMPORARY MOD
            .order_by("-num")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsRecipientsList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("recipient__description")
            .annotate(num=Count("id"))
            .order_by("-num")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsTargetsList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            target__isnull=False,
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("target__description")
            .annotate(num=Count("id"))
            .order_by("target__id")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsMethodsOfExecutionList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            method_of_execution__isnull=False,
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("method_of_execution__description")
            .annotate(num=Count("id"))
            .order_by("-num")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsGeographicalDimensionList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            geographical_dimension__isnull=False,
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("geographical_dimension")
            .annotate(num=Count("id"))
            .order_by("geographical_dimension")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsOrganizingSubjectList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            organizing_subject__isnull=False,
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events
            .values("organizing_subject")
            .annotate(num=Count("id"))
            .order_by("organizing_subject")
        )
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsPromoChannelList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events.values("promo_channel__description")
            .annotate(num=Count("id"))
            .order_by("promo_channel__description")
        )
        
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsPatronageRequestedList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events.aggregate(
                yes=Count("id", filter=Q(patronage_requested=True), distinct=True),
                no=Count("id", filter=Q(patronage_requested=False)),
            )
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsMonitoringDataProvidedList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEvent.objects.filter(
            is_active=True,
            operator_evaluation_success=True,
            operator_evaluation_date__isnull=False,
            start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(structure__unique_code=kwargs["structure"])

        events = (
            events.aggregate(
                yes=Count("id", filter=Q(report__isnull=False), distinct=True),
                no=Count("id", filter=Q(report__isnull=True)),
            )
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsImpactEvaluationList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEvent.objects.filter(
            is_active=True,
            operator_evaluation_success=True,
            operator_evaluation_date__isnull=False,
            start__year=kwargs["year"],
        )

        if kwargs.get("structure"):
            events = events.filter(structure__unique_code=kwargs["structure"])
            
        events = (
            events.aggregate(
                yes=Count(
                    "id",
                    filter=Q(report__isnull=False, report__impact_evaluation=True),
                    distinct=True,
                ),
                no=Count(
                    "id",
                    filter=Q(report__isnull=True)
                    | Q(report__isnull=False, report__impact_evaluation=False),
                ),
            )
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventsScientificAreasList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []

        qfilter = Q(
            publicengagementeventreport__event__is_active=True,
            publicengagementeventreport__event__operator_evaluation_success=True,
            publicengagementeventreport__event__operator_evaluation_date__isnull=False,
            publicengagementeventreport__event__start__year=kwargs["year"],
        )
        
        if kwargs.get("structure"):
            qfilter &= Q(publicengagementeventreport__event__structure__unique_code=kwargs["structure"])
            
        events = PublicEngagementEventScientificArea.objects.annotate(
            number=Count(
                "publicengagementeventreport",
                filter=qfilter
            )
        ).values("description", "number")

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventCollaboratorTypesList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
            
        events = PublicEngagementEventReport.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            collaborator_type__isnull=False,
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events.values("collaborator_type__description")
            .annotate(num=Count("id"))
            .order_by("collaborator_type__description")
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )

        
class PublicEngagementEventInvolvedPersonnelList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]
        
    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            involved_personnel__isnull=False,
        )

        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])
            
        events = (
            events.values(
                "involved_personnel__last_name",
                "involved_personnel__first_name", 
            )
            .annotate(num=Count("id"))
            .order_by("-num", "involved_personnel__last_name")
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )

        
class PublicEngagementEventInvolvedStructuresList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]
        
    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
            
        events = PublicEngagementEventData.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
            involved_structure__isnull=False,
        )
        
        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = (
            events.values("involved_structure__name")
            .annotate(num=Count("id"))
            .order_by("-num", "involved_structure__name")
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventAudience(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]
        
    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEventReport.objects.filter(
            event__is_active=True,
            event__operator_evaluation_success=True,
            event__operator_evaluation_date__isnull=False,
            event__start__year=kwargs["year"],
        )
        
        if kwargs.get("structure"):
            events = events.filter(event__structure__unique_code=kwargs["structure"])

        events = events.aggregate(value=Round(Avg('participants')))
        
        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )


class PublicEngagementEventRerefentsList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsManager]
        
    def get_queryset(self, **kwargs):
        if not kwargs.get("year"):
            return []
        events = PublicEngagementEvent.objects.filter(
            is_active=True,
            operator_evaluation_success=True,
            operator_evaluation_date__isnull=False,
            start__year=kwargs["year"],
        )
        if kwargs.get("structure"):
            events = events.filter(structure__unique_code=kwargs["structure"])
        
        events = (
            events.values(
                "referent__last_name",
                "referent__first_name",
            )
            .annotate(num=Count("id"))
            .order_by("-num", "referent__last_name")
        )

        return events

    def get(self, request):
        filter_conditions = get_user_filter_queryset(user=request.user)
        return Response(
            self.get_queryset(
                year=request.GET.get("year"), 
                structure=request.GET.get("structure")
            ).filter(filter_conditions)
        )
