from datetime import datetime, timedelta
import json
from unittest import TestCase, main
from unittest.mock import patch

import clock_jobs as clock


class ClockTest(TestCase):
    def test_all_minutes_and_rollover(self):
        for minute in range(1440):
            now = datetime(2026, 12, 31, 0, 0, 17, tzinfo=clock.CN) + timedelta(minutes=minute)
            if minute < 730:
                expected = '2026-12-31 12:10'
            elif minute < 1200:
                expected = '2026-12-31 20:00'
            else:
                expected = '2027-01-01 12:10'
            target = clock.next_slot(now)
            self.assertEqual(target.strftime('%Y-%m-%d %H:%M'), expected)
            plan = clock.prepare(now, expected)
            self.assertIn(plan['long'], range(0, 901, 180))
            self.assertIn(plan['medium'], range(0, 151, 30))
            self.assertIn(plan['short'], (0, 2, 5, 10, 15, 20, 25))
            delay = plan['long'] + plan['medium'] + plan['short']
            remaining = (target - now).total_seconds() - 60 * delay
            self.assertTrue(0 <= remaining < 300)

    def test_bootstrap_and_guard(self):
        now = datetime.now(clock.CN)
        self.assertEqual(clock.prepare(now, 'start')['short'], 2)
        with self.assertRaises(ValueError):
            clock.prepare(now, '2030-01-01 20:00')
        with self.assertRaises(ValueError):
            clock.wake(now + timedelta(hours=1))

    @patch.object(clock, 'request')
    def test_arm_and_repair(self, request):
        now = datetime(2026, 12, 21, 20, 0, tzinfo=clock.CN)
        at = '2026-12-22 12:10'
        for status in ('queued', 'waiting', 'in_progress', 'completed'):
            run = dict(display_title='Daily Hot clock ' + at, status=status, html_url='link')
            request.reset_mock()
            request.return_value = json.dumps({'workflow_runs': [run]})
            clock.arm(now, 'api/', 'fake')
            if status == 'completed':
                self.assertEqual(request.call_args.args[-1], {'ref': 'main', 'inputs': {'at': at}})
            else:
                self.assertEqual(request.call_count, 1)


if __name__ == '__main__':
    main()
