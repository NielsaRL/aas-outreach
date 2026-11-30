from django.db import models
from datetime import datetime
from .services.astronomy import calculate_twilight_times, calculate_moon_info, calculate_moonrise
from django.core.exceptions import ValidationError
from multiselectfield import MultiSelectField
from django.contrib.auth.models import User
from django.db.models import Sum


# Create your models here.
class Partner(models.Model):

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "partner_type",
                    "scheduling_type",
                    "priority",
                ],
                condition=models.Q(partner_type="YEARLY"),
                name="unique_yearly_partner_scheduling_priority",
            ),
        ]

    PARTNER_TYPE_CHOICES = [
        ("YEARLY", "Yearly Partner"),
        ("AD_HOC", "Ad Hoc Event Requestor"),
    ]

    SCHEDULING_TYPE_CHOICES = [
        ("DARKEST", "Darkest Moon"),
        ("REQUESTS_MOON", "Requests some Moon"),
        ("NO_PREFERENCE", "No Preference"),
        ("CUSTOM", "Custom Rule"),
    ]

    partner_name = models.CharField(max_length=200)

    partner_type = models.CharField(
        max_length=20,
        choices=PARTNER_TYPE_CHOICES,
        default="YEARLY"
    )

    scheduling_type = models.CharField(
        max_length=30,
        choices=SCHEDULING_TYPE_CHOICES,
        default="DARKEST"
    )

    priority = models.IntegerField(default=3)
    events_per_year = models.IntegerField(default=1)

    SCHEDULING_STRATEGY_CHOICES = [
        ("STRICT", "Strict — Evenly Distributed"),
        ("FLEXIBLE", "Flexible — Dark-Sky Priority"),
    ]

    scheduling_strategy = models.CharField(
        max_length=10,
        choices=SCHEDULING_STRATEGY_CHOICES,
        default="STRICT",
        help_text=(
            "Strict scheduling favors evenly distributed events. "
            "Flexible scheduling prioritizes observing conditions "
            "while maintaining minimum spacing between events."
        ),
    )

    WEEKDAY_CHOICES = [
        ("0", "Monday"),
        ("1", "Tuesday"),
        ("2", "Wednesday"),
        ("3", "Thursday"),
        ("4", "Friday"),
        ("5", "Saturday"),
        ("6", "Sunday"),
    ]

    allowed_weekdays = MultiSelectField(
        choices=WEEKDAY_CHOICES,
        blank=True,
    )

    OCCURRENCE_CHOICES = [
        ("1", "First"),
        ("2", "Second"),
        ("3", "Third"),
        ("4", "Fourth"),
        ("5", "Fifth"),
        ("LAST", "Last"),
    ]

    allowed_weekday_occurrences = MultiSelectField(
        choices=OCCURRENCE_CHOICES,
        blank=True,
    )

    MONTH_CHOICES = [
        ("1", "January"),
        ("2", "February"),
        ("3", "March"),
        ("4", "April"),
        ("5", "May"),
        ("6", "June"),
        ("7", "July"),
        ("8", "August"),
        ("9", "September"),
        ("10", "October"),
        ("11", "November"),
        ("12", "December"),
    ]

    allowed_months = MultiSelectField(
        choices=MONTH_CHOICES,
        blank=True,
    )
    minimum_event_duration_minutes = models.IntegerField(
        null=True,
        blank=True,
        help_text="Minimum event duration in minutes. Example: 90"
    )

    maximum_event_duration_minutes = models.IntegerField(
        null=True,
        blank=True,
        help_text="Maximum event duration in minutes. Example: 180"
    )

    must_leave_by = models.TimeField(
        null=True,
        blank=True,
        help_text="Latest time the club must be off-site."
    )

    # Location info
    location_name = models.CharField(max_length=200, blank=True)
    address = models.CharField(max_length=500, blank=True)

    sky_brightness_sqm = models.FloatField(
        null=True,
        blank=True,
        help_text="Estimated sky brightness in mag/arcsec²."
    )

    auto_bortle_class = models.FloatField(
        null=True,
        blank=True,
        editable=False,
        help_text="Estimated Bortle class based on sky brightness."
    )

    latitude = models.FloatField(
        null=True,
        blank=True
    )

    longitude = models.FloatField(
        null=True,
        blank=True,
        help_text="Use negative longitude for North America, example: -97.7431"
    )

    timezone = models.CharField(
        max_length=100,
        default="America/Chicago"
    )

    # Contact info
    contact_name = models.CharField(max_length=200, blank=True)
    contact_role_title = models.CharField(max_length=200, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=50, blank=True)

    active = models.BooleanField(default=True)
    volunteer_arrival_instructions = models.TextField(
        blank=True,
        help_text="Recurring arrival instructions for volunteers at this partner/location."
    )

    meeting_location = models.CharField(
        max_length=200,
        blank=True,
        help_text="Where volunteers should meet upon arrival."
    )

    parking_instructions = models.TextField(
        blank=True,
        help_text="Recurring parking instructions for this partner/location."
    )

    setup_location_notes = models.TextField(
        blank=True,
        help_text="Recurring setup notes, such as where telescopes, tables, or check-in should go."
    )

    notes = models.TextField(blank=True)

    def clean(self):
        if self.latitude is not None:
            if not (-90 <= self.latitude <= 90):
                raise ValidationError(
                    "Latitude must be between -90 and 90 degrees."
                )

            if not (15 <= self.latitude <= 75):
                raise ValidationError(
                    "Latitude appears outside the expected US range."
                )

        if self.longitude is not None:
            if not (-180 <= self.longitude <= 180):
                raise ValidationError(
                    "Longitude must be between -180 and 180 degrees."
                )

            if self.longitude > 0:
                raise ValidationError(
                    "Longitude should be negative for North American locations."
                )

    def __str__(self):
        return self.partner_name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

class Volunteer(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="volunteer_profile",
    )

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)

    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)

    equipment_owned = models.TextField(
        blank=True,
        help_text="List equipment this volunteer owns, one item per line."
    )

    active = models.BooleanField(default=True)

    host_trained = models.BooleanField(
        default=False,
        help_text="Check if this volunteer is trained to host events."
    )

    outreach_committee = models.BooleanField(
        default=False,
        help_text="Member of the AAS Outreach Committee"
    )

    cleared_by_pfsp = models.BooleanField(
        default=False,
        help_text="Check if this volunteer is cleared by PFSP."
    )

    notes = models.TextField(blank=True)

    @property
    def volunteer_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def save(self, *args, **kwargs):
        if self.phone:
            digits = "".join(
                character
                for character in self.phone
                if character.isdigit()
            )

            if len(digits) == 10:
                self.phone = (
                    f"{digits[:3]}-"
                    f"{digits[3:6]}-"
                    f"{digits[6:]}"
                )

        super().save(*args, **kwargs)

    def __str__(self):
        return self.volunteer_name

class ScheduledEvent(models.Model):

    STATUS_CHOICES = [
        ("REQUESTED", "Requested"),
        ("PLANNED", "Planned"),
        ("CONFIRMED", "Confirmed"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
        ("RESCHEDULED", "Rescheduled"),
    ]

    EVENT_TITLE_CHOICES = [
        ("STAR_PARTY", "Star Party"),
        ("SOLAR_OUTREACH", "Solar Outreach"),
        ("STEAM_EVENT", "STEAM Event"),
        ("CUSTOM", "Custom"),
        ("LIBRARY_PROGRAM", "Library Program (Retired)"),
        ("SIDEWALK_ASTRONOMY", "Sidewalk Astronomy (Retired)"),
    ]

    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE
    )

    event_title_type = models.CharField(
        max_length=30,
        choices=EVENT_TITLE_CHOICES,
        default="STAR_PARTY"
    )

    custom_event_title = models.CharField(
        max_length=100,
        blank=True,
        help_text="Only use this if Event title type is Custom."
    )

    event_name = models.CharField(
        max_length=200,
        editable=False
    )

    event_date = models.DateField()

    date_confirmed = models.BooleanField(
        default=False,
        help_text="Check this once the event date has been confirmed."
    )

    allow_scheduling_conflict = models.BooleanField(
        default=False,
        help_text=(
            "Check this to intentionally allow another active "
            "event to be scheduled on the same date."
        ),
    )

    allow_blackout_override = models.BooleanField(
        "Allow scheduling during blackout",
        default=False,
        help_text=(
            "Override a one-time or recurring scheduling blackout "
            "for this event. This does not override conflicts "
            "with other scheduled events."
        ),
    )

    allow_volunteer_registration = models.BooleanField(
        default=True,
        help_text=(
            "Uncheck for information-only events that do not "
            "require volunteer registration."
        ),
    )

    show_on_public_website = models.BooleanField(
        "Show on public outreach website",
        default=False,
        help_text=(
            "Display this event in the public outreach gallery "
            "when it is confirmed and current or upcoming. "
            "Uncheck to keep the event hidden from the public website."
        ),
    )

    host = models.ForeignKey(
        Volunteer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hosted_events",
        limit_choices_to={
            "active": True,
            "host_trained": True,
        },
        help_text="Select the trained AAS host, if applicable."
    )

    manual_host_name = models.CharField(
        max_length=200,
        blank=True,
        help_text="Use this for private parties or events hosted by someone not in the volunteer list."
    )

    sunset_time = models.TimeField(null=True, blank=True)
    civil_dusk_time = models.TimeField(null=True, blank=True)
    nautical_dusk_time = models.TimeField(null=True, blank=True)

    moon_phase = models.CharField(
        max_length=50,
        blank=True
    )

    moon_illumination = models.FloatField(
        null=True,
        blank=True,
        help_text="Moon illumination percentage."
    )

    moonrise_time = models.TimeField(
        null=True,
        blank=True,
        help_text=(
            "Automatically calculated local moonrise time "
            "for the event date. Blank if no moonrise occurs."
        ),
    )

    suggested_talk_start_time = models.TimeField(
        null=True,
        blank=True,
        help_text="Suggested 30-minute talk start time."
    )

    suggested_laser_tour_time = models.TimeField(
        null=True,
        blank=True,
        help_text="Suggested laser constellation tour start time."
    )
    start_time = models.TimeField(
        null=True,
        blank=True
    )

    end_time = models.TimeField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="PLANNED"
    )

    expected_attendance = models.IntegerField(
        null=True,
        blank=True
    )

    weather_heat_index_f = models.FloatField(null=True, blank=True)
    weather_temperature_f = models.FloatField(null=True, blank=True)
    weather_wind_speed_mph = models.FloatField(null=True, blank=True)
    weather_precipitation_probability = models.IntegerField(null=True, blank=True)
    weather_cloud_cover_percent = models.IntegerField(null=True, blank=True)

    weather_rain_text = models.CharField(max_length=100, blank=True)
    weather_thunder_text = models.CharField(max_length=100, blank=True)

    weather_watch_text = models.CharField(max_length=255, blank=True)
    weather_warning_text = models.CharField(max_length=255, blank=True)
    weather_summary = models.CharField(max_length=255, blank=True)
    weather_last_checked = models.DateTimeField(null=True, blank=True)
    event_specific_instructions = models.TextField(
        blank=True,
        help_text="Special instructions for this event only. Use the Partner record for recurring location instructions."
    )
    notes = models.TextField(blank=True)

    def clean(self):
        super().clean()

        if not self.event_date:
            return

        # Cancelled events do not block scheduling.
        if self.status == "CANCELLED":
            return

        errors = []

        # 1. Check for existing events on the same date.
        if not self.allow_scheduling_conflict:
            conflicting_events = ScheduledEvent.objects.filter(
                event_date=self.event_date
            ).exclude(
                status="CANCELLED"
            ).exclude(
                pk=self.pk
            )

            if conflicting_events.exists():
                conflicting_names = ", ".join(
                    conflicting_events.values_list("event_name", flat=True)[:5]
                )

                errors.append(
                    "Another event is already scheduled for this date: "
                    f"{conflicting_names}. "
                    "To schedule multiple events on this date, "
                    "check 'Allow scheduling conflict'."
                )

        # 2. Check one-time and recurring scheduling blackouts.
        if not self.allow_blackout_override:
            from outreach.services.scheduler import date_is_blackout

            if date_is_blackout(self.event_date):
                errors.append(
                    "This date is unavailable due to a scheduling blackout. "
                    "To schedule an event on this date, "
                    "check 'Allow scheduling during blackout'."
                )

        # Report all applicable scheduling restrictions.
        if errors:
            raise ValidationError({
                "event_date": errors
            })

    def host_display(self):
        if self.host:
            return self.host.volunteer_name
        if self.manual_host_name:
            return self.manual_host_name
        return "No host assigned"

    def save(self, *args, **kwargs):
        formatted_date = self.event_date.strftime("%B %d, %Y")

        title_label = dict(self.EVENT_TITLE_CHOICES).get(
            self.event_title_type,
            "Star Party"
        )

        if self.event_title_type == "CUSTOM" and self.custom_event_title:
            title_label = self.custom_event_title

        location_label = self.partner.location_name or self.partner.partner_name

        self.event_name = (
            f"{location_label} "
            f"{title_label} - "
            f"{formatted_date}"
        )

        if (
            self.event_title_type != "STEAM_EVENT"
            and self.event_date
            and self.partner_id
        ):
            twilight_data = calculate_twilight_times(
                event_date=self.event_date,
                latitude=self.partner.latitude,
                longitude=self.partner.longitude,
                timezone_name=self.partner.timezone,
            )

            self.sunset_time = twilight_data["sunset_time"]
            self.civil_dusk_time = twilight_data["civil_dusk_time"]
            self.nautical_dusk_time = twilight_data["nautical_dusk_time"]
            self.suggested_talk_start_time = twilight_data["suggested_talk_start_time"]
            self.suggested_laser_tour_time = twilight_data["suggested_laser_tour_time"]
            moon_data = calculate_moon_info(
                event_date=self.event_date,
                timezone_name=self.partner.timezone,
            )

            self.moon_phase = moon_data["moon_phase"]
            self.moon_illumination = moon_data["moon_illumination"]
            if (
                self.partner.latitude is not None
                and self.partner.longitude is not None
            ):
                moonrise = calculate_moonrise(
                    event_date=self.event_date,
                    latitude=self.partner.latitude,
                    longitude=self.partner.longitude,
                    timezone_name=self.partner.timezone,
                )

                self.moonrise_time = (
                    moonrise.time().replace(tzinfo=None)
                    if moonrise is not None
                    else None
                )
            else:
                self.moonrise_time = None

        super().save(*args, **kwargs)

        from outreach.services.checklists import (
            create_checklist_items_for_event,
            create_cancellation_checklist_items_for_event,
        )

        create_checklist_items_for_event(self)

        if self.status == "CANCELLED":
            create_cancellation_checklist_items_for_event(self)

        if self.status == "CONFIRMED":
            EventLog.objects.get_or_create(event=self)

    volunteer_capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum number of volunteers allowed to sign up. Leave blank for unlimited.",
    )

    @property
    def volunteer_count(self):
        return self.event_volunteers.count()

    @property
    def volunteer_spots_remaining(self):
        if self.volunteer_capacity is None:
            return None

        return max(
            self.volunteer_capacity - self.volunteer_count,
            0,
        )

    @property
    def volunteer_signup_full(self):
        if self.volunteer_capacity is None:
            return False

        return self.volunteer_count >= self.volunteer_capacity

    @property
    def telescope_count(self):
        total = self.event_volunteers.aggregate(
            total=Sum("telescope_count")
        )["total"]

        return total or 0

    def __str__(self):
        return self.event_name

class EventChecklist(ScheduledEvent):
    class Meta:
        proxy = True
        verbose_name = "Event Checklist"
        verbose_name_plural = "Event Checklists"

class RecurringBlackoutRule(models.Model):

    OCCURRENCE_CHOICES = [
        (1, "First"),
        (2, "Second"),
        (3, "Third"),
        (4, "Fourth"),
        (5, "Fifth"),
        (-1, "Last"),
    ]

    WEEKDAY_CHOICES = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
        (7, "Last weekday (Monday–Friday)"),
    ]

    occurrence = models.IntegerField(
        choices=OCCURRENCE_CHOICES,
        help_text="Which occurrence of the selected weekday is unavailable.",
    )

    weekday = models.IntegerField(
        choices=WEEKDAY_CHOICES,
        help_text="Day of the week to block.",
    )

    month = models.PositiveSmallIntegerField(
        choices=[
            (0, "Every month"),
            (1, "January"),
            (2, "February"),
            (3, "March"),
            (4, "April"),
            (5, "May"),
            (6, "June"),
            (7, "July"),
            (8, "August"),
            (9, "September"),
            (10, "October"),
            (11, "November"),
            (12, "December"),
        ],
        default=0,
        help_text="Apply this rule every month or only in a specific month.",
    )

    reason = models.CharField(
        max_length=255,
        help_text="Reason these recurring dates are unavailable.",
    )

    active = models.BooleanField(
        default=True,
        help_text="Uncheck to temporarily disable this blackout rule.",
    )

    class Meta:
        ordering = ("month", "weekday", "occurrence")
        verbose_name = "Recurring Blackout Rule"
        verbose_name_plural = "Recurring Blackout Rules"

    def __str__(self):
        return (
            f"{self.get_occurrence_display()} "
            f"{self.get_weekday_display()} "
            f"({self.get_month_display()}) — {self.reason}"
        )

class BlackoutDate(models.Model):
    blackout_date = models.DateField(
        unique=True,
        help_text="Date that should not be used by the yearly scheduler.",
    )

    reason = models.CharField(
        max_length=255,
        help_text="Reason this date is unavailable.",
    )

    active = models.BooleanField(
        default=True,
        help_text="Uncheck to allow this date to be scheduled without deleting the blackout record.",
    )

    class Meta:
        ordering = ("blackout_date",)
        verbose_name = "Blackout Date"
        verbose_name_plural = "Blackout Dates"

    def __str__(self):
        return f"{self.blackout_date} — {self.reason}"


class EventVolunteer(models.Model):

    ROLE_CHOICES = [
        ("TELESCOPE", "Telescope"),
        ("SUPPORT", "Welcome / Junior Astronomy Display/ Telescope Petting Zoo"),
        ("OTHER", "Other"),
    ]

    event = models.ForeignKey(
        ScheduledEvent,
        on_delete=models.CASCADE,
        related_name="event_volunteers",
    )

    volunteer = models.ForeignKey(
        Volunteer,
        on_delete=models.CASCADE,
        related_name="event_assignments",
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="TELESCOPE",
    )

    telescope_count = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Number of telescopes this volunteer plans to bring.",
    )

    notes = models.TextField(blank=True)

    def clean(self):
        super().clean()

        if self.role == "TELESCOPE":
            if self.telescope_count is None or self.telescope_count < 1:
                raise ValidationError(
                    {
                        "telescope_count": (
                            "Telescope volunteers must bring at least one telescope."
                        )
                    }
                )
        else:
            self.telescope_count = None

    def __str__(self):
        return f"{self.volunteer.volunteer_name} - {self.event.event_name}"

class EventLog(models.Model):

    event = models.OneToOneField(
        ScheduledEvent,
        on_delete=models.CASCADE,
        related_name="event_log"
    )

    actual_start_time = models.TimeField(
        null=True,
        blank=True
    )

    actual_end_time = models.TimeField(
        null=True,
        blank=True
    )

    attendance = models.IntegerField(
        null=True,
        blank=True
    )

    weather_conditions = models.CharField(
        max_length=200,
        blank=True
    )

    sky_conditions = models.CharField(
        max_length=200,
        blank=True
    )

    notes = models.TextField(blank=True)

    follow_up_needed = models.TextField(blank=True)

    def __str__(self):
        return (
            f"{self.event.partner.partner_name} - "
            f"{self.event.event_name} "
            f"({self.event.event_date})"
        )

class AstronomicalTarget(models.Model):

    TARGET_TYPE_CHOICES = [
        ("PLANET", "Planet"),
        ("METEOR_SHOWER", "Meteor Shower"),
        ("DSO", "Deep Sky Object"),
        ("COMET", "Comet"),
        ("ECLIPSE", "Eclipse"),
        ("CONSTELLATION", "Constellation"),
        ("MOON", "Moon"),
        ("OTHER", "Other"),
    ]

    name = models.CharField(max_length=200)

    target_type = models.CharField(
        max_length=30,
        choices=TARGET_TYPE_CHOICES
    )

    constellation = models.CharField(
        max_length=100,
        blank=True
    )

    MONTH_CHOICES = [
        ("1", "January"),
        ("2", "February"),
        ("3", "March"),
        ("4", "April"),
        ("5", "May"),
        ("6", "June"),
        ("7", "July"),
        ("8", "August"),
        ("9", "September"),
        ("10", "October"),
        ("11", "November"),
        ("12", "December"),
    ]

    best_months = MultiSelectField(
        choices=MONTH_CHOICES,
        blank=True,
        help_text="Leave blank if this target is useful year-round."
    )

    visible_during_event = models.BooleanField(
        default=True,
        help_text="Check if this is usually something to observe, not just discuss."
    )

    discussion_only = models.BooleanField(
        default=False,
        help_text="Check if this is mainly an interesting talking point."
    )

    outreach_notes = models.TextField(
        blank=True,
        help_text="Public-friendly notes or talking points."
    )

    active = models.BooleanField(default=True)

    ra_hours = models.FloatField(null=True, blank=True)
    dec_degrees = models.FloatField(null=True, blank=True)

    representative_point = models.CharField(
        max_length=100,
        blank=True,
        help_text="What these coordinates represent."
    )

    def __str__(self):
        return f"{self.name} ({self.get_target_type_display()})"

class EventTarget(models.Model):
    event = models.ForeignKey(
        ScheduledEvent,
        on_delete=models.CASCADE,
        related_name="event_targets"
    )

    target = models.ForeignKey(
        AstronomicalTarget,
        on_delete=models.CASCADE,
        related_name="event_appearances"
    )

    can_observe_during_event = models.BooleanField(default=True)

    good_talking_point = models.BooleanField(default=True)

    altitude_degrees = models.FloatField(null=True, blank=True)

    azimuth_degrees = models.FloatField(null=True, blank=True)

    visible_start_time = models.TimeField(null=True, blank=True)
    visible_end_time = models.TimeField(null=True, blank=True)

    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "target"],
                name="unique_event_target",
            )
        ]

    def __str__(self):
        return f"{self.event.event_name} - {self.target.name}"

class SuggestedEvent(models.Model):

    STATUS_CHOICES = [
        ("SUGGESTED", "Suggested"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE,
        related_name="suggested_events",
    )
    scheduler_run = models.ForeignKey(
        "SchedulerRun",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="suggested_events",
    )

    suggested_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    sunset_time = models.TimeField(null=True, blank=True)

    manual_entry = models.BooleanField(
        default=False,
        help_text="Check if this suggestion was manually entered and should be preserved."
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="SUGGESTED",
    )

    rejection_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["partner", "suggested_date"],
                name="unique_partner_suggested_date",
            )
        ]

    def __str__(self):
        return f"{self.partner.partner_name} - {self.suggested_date} ({self.status})"

class SchedulerRun(models.Model):

    start_date = models.DateField()
    end_date = models.DateField()

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    run_scheduler = models.BooleanField(
        default=False,
        help_text="Check this and save to generate suggested events for this date range."
    )

    def save(self, *args, **kwargs):
        should_run = self.run_scheduler

        self.run_scheduler = False

        super().save(*args, **kwargs)

        if should_run:
            from .services.scheduler import optimize_suggested_events

            optimize_suggested_events(
                start_date=self.start_date,
                end_date=self.end_date,
                dry_run=False,
                scheduler_run=self,
            )

    def __str__(self):
        return f"Scheduler Run: {self.start_date} to {self.end_date}"

class EventChecklistItem(models.Model):
    STATUS_CHOICES = [
        ("TODO", "To Do"),
        ("DONE", "Completed"),
        ("NA", "Not Applicable"),
    ]

    event = models.ForeignKey(
        ScheduledEvent,
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )

    title = models.CharField(max_length=200)

    description = models.TextField(blank=True)

    due_date = models.DateField(
        null=True,
        blank=True,
    )

    days_before_event = models.IntegerField(
        null=True,
        blank=True,
        help_text="Example: 10 means due 10 days before the event.",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="TODO",
    )

    cancellation_item = models.BooleanField(
        default=False,
        help_text="Checked if this item was added because the event was cancelled.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "days_before_event", "title"]

    def __str__(self):
        return f"{self.event.event_name} - {self.title}"

class PartnerLocationResource(models.Model):
    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE,
        related_name="location_resources",
    )

    file = models.FileField(
        upload_to="partner_location_resources/",
    )

    caption = models.CharField(
        max_length=255,
        blank=True,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    active = models.BooleanField(
        default=True,
    )

    class Meta:
        ordering = (
            "sort_order",
            "id",
        )

    def __str__(self):
        if self.caption:
            return f"{self.partner} — {self.caption}"

        return f"{self.partner} — Location Resource"

    @property
    def is_image(self):
        if not self.file:
            return False

        filename = self.file.name.lower()

        return filename.endswith(
            (
                ".png",
                ".jpg",
                ".jpeg",
                ".gif",
                ".webp",
            )
        )

    @property
    def is_pdf(self):
        if not self.file:
            return False

        return self.file.name.lower().endswith(".pdf")
