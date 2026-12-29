from __future__ import annotations

import asyncio
import subprocess
import unittest
from unittest.mock import AsyncMock
from unittest.mock import call
from unittest.mock import patch

# Importing the CLI normally opens the user's log file in write mode.
with patch("logging.config.dictConfig"):
    import gh_notifs


class RetryTests(unittest.TestCase):
    def setUp(self) -> None:
        logger = patch.object(gh_notifs, "logger")
        self.logger = logger.start()
        self.addCleanup(logger.stop)

    def test_pagination_restarts_without_partial_output(self) -> None:
        failed = subprocess.CompletedProcess([], 1, "[1]", "gh: Bad Gateway (HTTP 502)")
        success = subprocess.CompletedProcess([], 0, "[1][2]", "")
        with patch("subprocess.run", side_effect=[failed, success]) as run, patch(
            "time.sleep"
        ) as sleep:
            result = gh_notifs._gh_api("notifications", paginate=True)
        self.assertEqual(result, [1, 2])
        sleep.assert_called_once_with(1)
        command = ("gh", "api", "--paginate", "notifications")
        self.assertEqual([c.args[0] for c in run.call_args_list], [command, command])

    def test_stops_after_three_attempts(self) -> None:
        failed = subprocess.CompletedProcess([], 1, "", "gh: HTTP 503")
        with patch("subprocess.run", return_value=failed) as run, patch(
            "time.sleep"
        ) as sleep:
            with self.assertRaises(SystemExit) as error:
                gh_notifs._gh_api("user")
        self.assertEqual(error.exception.code, 1)
        self.assertEqual(run.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(1), call(2)])
        self.logger.error.assert_called_once()

    def test_non_transient_failures_are_not_retried(self) -> None:
        for code, message in (
            (1, "gh: Forbidden (HTTP 403)"),
            (1, "gh: Not Found (HTTP 404)"),
            (1, "gh: HTTP 429"),
            (1, "gh: unknown flag"),
            (2, "cancelled"),
            (4, "authentication required"),
        ):
            failed = subprocess.CompletedProcess([], code, "", message)
            with self.subTest(message=message), patch(
                "subprocess.run", return_value=failed
            ) as run, patch("time.sleep") as sleep:
                with self.assertRaises(SystemExit) as error:
                    gh_notifs._gh_api("user")
                run.assert_called_once()
                sleep.assert_not_called()
                self.assertEqual(error.exception.code, code)

    def test_async_retries_a_connection_failure(self) -> None:
        failed = AsyncMock()
        failed.communicate.return_value = (b"", b"error connecting to api.github.com")
        failed.wait.return_value = 1
        success = AsyncMock()
        success.communicate.return_value = (b'{"id":42}', b"")
        success.wait.return_value = 0
        with patch(
            "asyncio.create_subprocess_exec", side_effect=[failed, success]
        ) as start, patch("asyncio.sleep") as sleep:
            result = asyncio.run(
                gh_notifs._gh_api_async("repos/example/project/pulls/1")
            )
        self.assertEqual(result, {"id": 42})
        self.assertEqual(start.await_count, 2)
        sleep.assert_awaited_once_with(1)
        self.assertEqual(start.call_args_list[0], start.call_args_list[1])

    def test_async_stops_on_authentication_failure(self) -> None:
        failed = AsyncMock()
        failed.communicate.return_value = (b"", b"authentication required")
        failed.wait.return_value = 4
        with patch(
            "asyncio.create_subprocess_exec", return_value=failed
        ) as start, patch("asyncio.sleep") as sleep:
            with self.assertRaises(SystemExit) as error:
                asyncio.run(gh_notifs._gh_api_async("repos/example/project/pulls/1"))
        self.assertEqual(error.exception.code, 4)
        start.assert_awaited_once()
        sleep.assert_not_awaited()
