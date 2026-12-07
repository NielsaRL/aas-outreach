from datetime import timedelta

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render, get_object_or_404
from django.utils import timezone
from django.contrib import messages
from outreach.models import ScheduledEvent

def public_home(request):
    today = timezone.localdate()

    events = (
        ScheduledEvent.objects
        .filter(
            event_date__gte=today,
            status__in=[
                "PLANNED",
                "CONFIRMED",
                "CANCELLED",
                "RESCHEDULED",
            ],
        )
        .order_by("event_date", "start_time", "pk")
    )

    featured_event = events.filter(
        status__in=["PLANNED", "CONFIRMED"]
    ).first()

    if featured_event:
        upcoming_events = list(
            events.exclude(pk=featured_event.pk)[:8]
        )
    else:
        upcoming_events = list(events[:9])

    return render(
        request,
        "outreach/public_home.html",
        {
            "featured_event": featured_event,
            "upcoming_events": upcoming_events,
        },
    )