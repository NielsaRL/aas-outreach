from django.test import TestCase
from django.test import TestCase
from outreach.models import Partner, SchedulerRun, SuggestedEvent
# Create your tests here.
from datetime import date, timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase

from outreach.services.scheduler import (
    partner_date_has_spacing_conflict,
    choose_best_candidate_for_partner_slot,
)


class PartnerSpacingTests(SimpleTestCase):

    def test_rejects_dates_less_than_21_days_apart(self):
        existing_dates = {date(2027, 6, 5)}

        self.assertTrue(
            partner_date_has_spacing_conflict(
                event_date=date(2027, 6, 19),
                partner_dates=existing_dates,
                minimum_gap_days=21,
            )
        )

    def test_allows_dates_exactly_21_days_apart(self):
        existing_dates = {date(2027, 6, 5)}

        self.assertFalse(
            partner_date_has_spacing_conflict(
                event_date=date(2027, 6, 26),
                partner_dates=existing_dates,
                minimum_gap_days=21,
            )
        )

    def test_checks_dates_before_and_after_existing_events(self):
        existing_dates = {date(2027, 6, 26)}

        self.assertTrue(
            partner_date_has_spacing_conflict(
                event_date=date(2027, 6, 12),
                partner_dates=existing_dates,
                minimum_gap_days=21,
            )
        )


class SchedulingStrategyTests(SimpleTestCase):

    def setUp(self):
        self.candidates = [
            {
                "event_date": date(2027, 6, 5),
                "score": 1300,
            },
            {
                "event_date": date(2027, 6, 26),
                "score": 1390,
            },
            {
                "event_date": date(2027, 7, 3),
                "score": 1350,
            },
        ]

    def choose(self, strategy, used_months=None):
        partner = SimpleNamespace(
            scheduling_strategy=strategy,
            events_per_year=6,
        )

        return choose_best_candidate_for_partner_slot(
            partner=partner,
            partner_candidates=self.candidates,
            target_month=6,
            used_dates=set(),
            existing_suggested_dates=set(),
            used_months=used_months or set(),
            partner_dates=set(),
        )

    def test_strict_strategy_prevents_second_event_in_month(self):
        chosen = self.choose(
            strategy="STRICT",
            used_months={6},
        )

        self.assertEqual(
            chosen["event_date"],
            date(2027, 7, 3),
        )

    def test_flexible_strategy_can_reuse_month(self):
        chosen = self.choose(
            strategy="FLEXIBLE",
            used_months={6},
        )

        self.assertEqual(
            chosen["event_date"],
            date(2027, 6, 26),
        )

    def test_strict_strategy_prefers_target_month(self):
        chosen = self.choose(strategy="STRICT")

        self.assertEqual(
            chosen["event_date"],
            date(2027, 6, 26),
        )

    def test_existing_calendar_dates_are_excluded(self):
        partner = SimpleNamespace(
            scheduling_strategy="FLEXIBLE",
            events_per_year=6,
        )

        chosen = choose_best_candidate_for_partner_slot(
            partner=partner,
            partner_candidates=self.candidates,
            target_month=6,
            used_dates={date(2027, 6, 26)},
            existing_suggested_dates=set(),
            used_months=set(),
            partner_dates=set(),
        )

        self.assertNotEqual(
            chosen["event_date"],
            date(2027, 6, 26),
        )

class SchedulerRunDeletionTests(TestCase):

    def test_deleting_run_preserves_approved_and_manual_suggestions(self):
        # Use an existing partner model instance without needing
        # to supply every required Partner field.
        partner = Partner.objects.create(
            partner_name="Scheduler Test Partner",
        )

        run = SchedulerRun.objects.create(
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
            notes="Automated cleanup test",
            run_scheduler=False,
        )

        pending = SuggestedEvent.objects.create(
            partner=partner,
            scheduler_run=run,
            suggested_date=date(2027, 1, 9),
            status="SUGGESTED",
            manual_entry=False,
        )

        rejected = SuggestedEvent.objects.create(
            partner=partner,
            scheduler_run=run,
            suggested_date=date(2027, 2, 6),
            status="REJECTED",
            manual_entry=False,
        )

        approved = SuggestedEvent.objects.create(
            partner=partner,
            scheduler_run=run,
            suggested_date=date(2027, 3, 6),
            status="APPROVED",
            manual_entry=False,
        )

        manual = SuggestedEvent.objects.create(
            partner=partner,
            scheduler_run=run,
            suggested_date=date(2027, 4, 3),
            status="SUGGESTED",
            manual_entry=True,
        )

        run.delete()

        self.assertFalse(
            SuggestedEvent.objects.filter(pk=pending.pk).exists()
        )

        self.assertFalse(
            SuggestedEvent.objects.filter(pk=rejected.pk).exists()
        )

        self.assertTrue(
            SuggestedEvent.objects.filter(pk=approved.pk).exists()
        )

        self.assertTrue(
            SuggestedEvent.objects.filter(pk=manual.pk).exists()
        )

        approved.refresh_from_db()
        manual.refresh_from_db()

        self.assertIsNone(approved.scheduler_run)
        self.assertIsNone(manual.scheduler_run)

from datetime import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from outreach.models import (
    ScheduledEvent,
    Volunteer,
    EventVolunteer,
)


class VolunteerEventVisibilityTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()

        cls.user = get_user_model().objects.create_user(
            username="test_volunteer",
            password="test-password-123",
        )

        cls.volunteer = Volunteer.objects.create(
            user=cls.user,
            first_name="Test",
            last_name="Volunteer",
            active=True,
        )

        cls.partner = Partner.objects.create(
            partner_name="Visibility Test Partner",
        )

        cls.events = {}

        for offset, status in enumerate(
            [
                "REQUESTED",
                "CANCELLED",
                "RESCHEDULED",
                "PLANNED",
                "CONFIRMED",
                "COMPLETED",
            ],
            start=1,
        ):
            cls.events[status] = ScheduledEvent.objects.create(
                partner=cls.partner,
                event_title_type="STEAM_EVENT",
                event_date=cls.today + timedelta(days=offset),
                start_time=time(18, 0),
                end_time=time(20, 0),
                status=status,
                allow_volunteer_registration=True,
                show_on_public_website=True,
                allow_blackout_override=True,
            )

        cls.private_event = ScheduledEvent.objects.create(
            partner=cls.partner,
            event_title_type="STEAM_EVENT",
            event_date=cls.today + timedelta(days=7),
            status="CONFIRMED",
            show_on_public_website=False,
            allow_blackout_override=True,
        )

        cls.past_event = ScheduledEvent.objects.create(
            partner=cls.partner,
            event_title_type="STEAM_EVENT",
            event_date=cls.today - timedelta(days=2),
            status="COMPLETED",
            allow_blackout_override=True,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_homepage_event_visibility(self):
        response = self.client.get(reverse("public_home"))

        self.assertEqual(response.status_code, 200)

        featured = response.context["featured_event"]

        self.assertIsNotNone(featured)
        self.assertEqual(featured.status, "PLANNED")

        visible_ids = {
            event.pk
            for event in response.context["upcoming_events"]
        }

        visible_ids.add(featured.pk)

        for status in (
            "PLANNED",
            "CONFIRMED",
            "CANCELLED",
            "RESCHEDULED",
        ):
            with self.subTest(status=status):
                self.assertIn(
                    self.events[status].pk,
                    visible_ids,
                )

        for status in ("REQUESTED", "COMPLETED"):
            with self.subTest(status=status):
                self.assertNotIn(
                    self.events[status].pk,
                    visible_ids,
                )

        self.assertIn(self.private_event.pk, visible_ids)
        self.assertNotIn(self.past_event.pk, visible_ids)

    def test_public_gallery_visibility(self):
        self.client.logout()

        response = self.client.get(
            reverse("public_event_gallery")
        )

        self.assertEqual(response.status_code, 200)

        for status in (
            "PLANNED",
            "CONFIRMED",
            "CANCELLED",
            "RESCHEDULED",
        ):
            with self.subTest(status=status):
                self.assertContains(
                    response,
                    self.events[status].event_name,
                )

        for status in ("REQUESTED", "COMPLETED"):
            with self.subTest(status=status):
                self.assertNotContains(
                    response,
                    self.events[status].event_name,
                )

        self.assertNotContains(
            response,
            self.private_event.event_name,
        )

        self.assertNotContains(
            response,
            self.past_event.event_name,
        )

    def test_volunteer_portal_visibility(self):
        response = self.client.get(
            reverse("volunteer_portal")
        )

        self.assertEqual(response.status_code, 200)

        visible_ids = {
            event.pk
            for event in response.context["available_events"]
        }

        expected_ids = {
            self.events[status].pk
            for status in (
                "PLANNED",
                "CONFIRMED",
                "CANCELLED",
                "RESCHEDULED",
            )
        }

        expected_ids.add(self.private_event.pk)

        self.assertEqual(visible_ids, expected_ids)

    @patch(
        "outreach.views.volunteer.calculate_moon_info",
        return_value={
            "moon_phase": "New Moon",
            "moon_illumination": 0,
            "moon_icon": "\U0001F311",
        },
    )
    def test_volunteer_calendar_visibility(self, mock_moon):
        months = {
            (event.event_date.year, event.event_date.month)
            for event in self.events.values()
        }

        visible_ids = set()

        for year, month in months:
            response = self.client.get(
                reverse("volunteer_calendar"),
                {"year": year, "month": month},
            )

            self.assertEqual(response.status_code, 200)

            for week in response.context["weeks"]:
                for day in week:
                    visible_ids.update(
                        event.pk for event in day["events"]
                    )

        for status in (
            "PLANNED",
            "CONFIRMED",
            "CANCELLED",
            "RESCHEDULED",
            "COMPLETED",
        ):
            with self.subTest(status=status):
                self.assertIn(
                    self.events[status].pk,
                    visible_ids,
                )

        self.assertNotIn(
            self.events["REQUESTED"].pk,
            visible_ids,
        )

    def test_requested_event_detail_is_hidden(self):
        response = self.client.get(
            reverse(
                "volunteer_event_detail",
                args=[self.events["REQUESTED"].pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_closed_events_have_no_signup_form(self):
        for status in (
            "CANCELLED",
            "RESCHEDULED",
            "COMPLETED",
        ):
            with self.subTest(status=status):
                response = self.client.get(
                    reverse(
                        "volunteer_event_detail",
                        args=[self.events[status].pk],
                    )
                )

                self.assertEqual(response.status_code, 200)
                self.assertIsNone(
                    response.context["signup_form"]
                )

    def test_closed_events_reject_direct_registration(self):
        for status in (
            "REQUESTED",
            "CANCELLED",
            "RESCHEDULED",
            "COMPLETED",
        ):
            with self.subTest(status=status):
                event = self.events[status]

                response = self.client.post(
                    reverse(
                        "volunteer_for_event",
                        args=[event.pk],
                    ),
                    {"role": "SUPPORT"},
                )

                expected_status = (
                    404 if status == "REQUESTED" else 302
                )

                self.assertEqual(
                    response.status_code,
                    expected_status,
                )

                self.assertFalse(
                    EventVolunteer.objects.filter(
                        event=event,
                        volunteer=self.volunteer,
                    ).exists()
                )

    def test_active_events_allow_registration(self):
        for status in ("PLANNED", "CONFIRMED"):
            with self.subTest(status=status):
                event = self.events[status]

                response = self.client.post(
                    reverse(
                        "volunteer_for_event",
                        args=[event.pk],
                    ),
                    {"role": "SUPPORT"},
                )

                self.assertEqual(response.status_code, 302)

                self.assertTrue(
                    EventVolunteer.objects.filter(
                        event=event,
                        volunteer=self.volunteer,
                    ).exists()
                )

    def test_information_only_event_rejects_registration(self):
        event = self.events["PLANNED"]

        ScheduledEvent.objects.filter(pk=event.pk).update(
            allow_volunteer_registration=False
        )

        response = self.client.post(
            reverse("volunteer_for_event", args=[event.pk]),
            {"role": "SUPPORT"},
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            EventVolunteer.objects.filter(
                event=event,
                volunteer=self.volunteer,
            ).exists()
        )

    def test_past_active_event_rejects_registration(self):
        event = self.events["PLANNED"]

        ScheduledEvent.objects.filter(pk=event.pk).update(
            event_date=self.today - timedelta(days=1)
        )

        response = self.client.post(
            reverse("volunteer_for_event", args=[event.pk]),
            {"role": "SUPPORT"},
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            EventVolunteer.objects.filter(
                event=event,
                volunteer=self.volunteer,
            ).exists()
        )

    def test_existing_registrations_survive_status_changes(self):
        for status in ("CANCELLED", "RESCHEDULED"):
            with self.subTest(status=status):
                event = self.events[status]

                ScheduledEvent.objects.filter(
                    pk=event.pk
                ).update(status="CONFIRMED")

                signup = EventVolunteer.objects.create(
                    event=event,
                    volunteer=self.volunteer,
                    role="SUPPORT",
                )

                event.refresh_from_db()
                event.status = status
                event.save()

                self.assertTrue(
                    EventVolunteer.objects.filter(
                        pk=signup.pk
                    ).exists()
                )

                response = self.client.get(
                    reverse("volunteer_portal")
                )

                self.assertEqual(response.status_code, 200)

                signed_up_ids = {
                    item.pk
                    for item in response.context["my_events"]
                }

                self.assertIn(event.pk, signed_up_ids)

    def test_cancelled_and_rescheduled_allow_withdrawal(self):
        for status in ("CANCELLED", "RESCHEDULED"):
            with self.subTest(status=status):
                event = self.events[status]

                signup = EventVolunteer.objects.create(
                    event=event,
                    volunteer=self.volunteer,
                    role="SUPPORT",
                )

                response = self.client.post(
                    reverse(
                        "cancel_volunteer_for_event",
                        args=[event.pk],
                    )
                )

                self.assertEqual(response.status_code, 302)

                self.assertFalse(
                    EventVolunteer.objects.filter(
                        pk=signup.pk
                    ).exists()
                )

    def test_completed_registration_cannot_be_withdrawn(self):
        signup = EventVolunteer.objects.create(
            event=self.past_event,
            volunteer=self.volunteer,
            role="SUPPORT",
        )

        response = self.client.post(
            reverse(
                "cancel_volunteer_for_event",
                args=[self.past_event.pk],
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            EventVolunteer.objects.filter(
                pk=signup.pk
            ).exists()
        )

    def test_withdrawal_requires_post(self):
        event = self.events["PLANNED"]

        signup = EventVolunteer.objects.create(
            event=event,
            volunteer=self.volunteer,
            role="SUPPORT",
        )

        response = self.client.get(
            reverse(
                "cancel_volunteer_for_event",
                args=[event.pk],
            )
        )

        self.assertEqual(response.status_code, 405)

        self.assertTrue(
            EventVolunteer.objects.filter(
                pk=signup.pk
            ).exists()
        )

    def test_historical_registration_remains_visible(self):
        EventVolunteer.objects.create(
            event=self.past_event,
            volunteer=self.volunteer,
            role="SUPPORT",
        )

        response = self.client.get(
            reverse("volunteer_portal")
        )

        self.assertEqual(response.status_code, 200)

        previous_ids = {
            event.pk
            for event in response.context["previous_events"]
        }

        self.assertIn(self.past_event.pk, previous_ids)