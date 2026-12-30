from datetime import timedelta
from unittest.mock import patch
from django.utils import timezone
from jobs.models import JobOpening, JobChangeEvent
from monitoring.services import monitor
from monitoring.tasks import dispatch_due
from .test_phase3 import ConnectorTests, serve

JOB = {"id": 1, "title": "Demo", "absolute_url": "https://example.com/j/1"}

class MonitoringTests(ConnectorTests.__base__):
    source = ConnectorTests.source

    def setUp(self):
        self.s = self.source("greenhouse")
        self.s.is_active = True
        self.s.save()

    def run_with(self, body, status=200):
        with serve(body, status):
            return monitor(self.s.pk, force=True)

    def age(self):
        JobOpening.objects.update(last_seen_at=timezone.now() - timedelta(hours=7))

    def test_missing_then_reappearing(self):
        other = {**JOB, "id": 2}
        self.run_with({"jobs": [JOB, other]})
        self.age()
        for _ in range(3):
            self.run_with({"jobs": [other]})
        job = JobOpening.objects.get(external_job_id="1")
        self.assertEqual(job.status, "possibly_closed")
        self.run_with({"jobs": [JOB, other]})
        job.refresh_from_db()
        self.assertEqual(job.status, "needs_recheck")
        self.assertEqual(list(job.events.order_by("pk").values_list("kind", flat=True)), ["new", "missing", "reappeared"])

    def test_failures_back_off_and_close_nothing(self):
        self.run_with({"jobs": [JOB]})
        self.age()
        for _ in range(5):
            self.run_with("", 500)
        self.s.refresh_from_db()
        self.assertEqual((self.s.consecutive_failures, JobOpening.objects.get().missed_checks), (5, 0))
        self.assertGreater(self.s.next_check_at, timezone.now() + timedelta(hours=23))

    def test_change_history(self):
        self.run_with({"jobs": [JOB]})
        self.run_with({"jobs": [{**JOB, "title": "New"}]})
        self.assertEqual(JobChangeEvent.objects.get(kind="updated").changes["title"], ["Demo", "New"])

    def test_lock_and_due_time(self):
        type(self.s).objects.update(locked_until=timezone.now() + timedelta(minutes=5))
        self.assertIsNone(monitor(self.s.pk, force=True))
        type(self.s).objects.update(locked_until=None, next_check_at=timezone.now() + timedelta(hours=1))
        self.assertIsNone(monitor(self.s.pk))
        with patch("monitoring.tasks.monitor_source.delay") as delay:
            dispatch_due()
        delay.assert_not_called()
