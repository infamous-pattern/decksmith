import asyncio
import copy
from test_companion_fixture import CompanionCase, until
from accessory_actions import perform
from test_accessory_actions import binding, ID


class Reliability(CompanionCase):
    async def test_controls_feedback_and_no_writes_on_start(self):
        self.assertEqual(self.panel.actual, {'on': True, 'brightness': 40})
        self.assertEqual(self.server.puts, 0)
        await self.command('on')
        self.assertTrue(self.panel.actual['on'])
        await self.command('up')
        self.assertEqual(self.panel.actual['brightness'], 45)
        await until(lambda: self.panel.snapshot()['feedback'] == '45%')
        await self.command('down')
        await self.command('off')
        self.assertEqual(self.panel.actual, {'on': False, 'brightness': 40})

    async def test_read_recovery_requires_explicit_reconnect(self):
        self.read_failed = True
        with self.assertRaises(OSError):
            await self.panel.refresh()
        self.read_failed = False
        await self.panel.refresh()
        self.assertFalse(self.panel.snapshot()['ready'])
        self.assertFalse((await self.panel.command({'command': 'on'}))['ok'])
        await self.command('reconnect')
        await until(lambda: self.panel.snapshot()['ready'])
        self.assertEqual(self.server.puts, 0)

    async def test_applied_write_lost_reply_never_replays(self):
        self.server.mode = 'applied-no-reply'
        self.panel.host.completion_timeout = .8
        await self.command('up')
        self.assertTrue(self.panel.host.outcome_unknown)
        self.assertFalse(self.panel.snapshot()['ready'])
        self.assertEqual(self.server.puts, 1)
        self.assertFalse((await self.panel.command({'command': 'up'}))['ok'])
        self.server.mode = 'normal'
        self.server.release.set()
        await self.command('reconnect')
        await until(lambda: self.panel.snapshot()['ready'])
        self.assertEqual(self.panel.actual['brightness'], 45)
        await asyncio.sleep(.5)
        self.assertEqual(self.server.puts, 1)

    async def test_plugin_crash_reconnect_reads_without_writes(self):
        self.panel.host.process.kill()
        await until(lambda: self.panel.host.failed.is_set())
        self.assertFalse(self.panel.snapshot()['ready'])
        self.assertFalse((await self.panel.command({'command': 'on'}))['ok'])
        await self.command('reconnect')
        await until(lambda: self.panel.snapshot()['ready'])
        self.assertEqual(self.server.puts, 0)

    async def test_failed_reconnect_can_be_retried(self):
        self.read_failed = True
        await self.command('reconnect')
        self.assertFalse(self.panel.snapshot()['ready'])
        self.assertFalse(self.panel.busy)
        self.read_failed = False
        await self.command('reconnect')
        await until(lambda: self.panel.snapshot()['ready'])
        self.assertEqual(self.server.puts, 0)

    async def test_rejects_other_targets_and_busy_commands(self):
        with self.assertRaises(ValueError):
            await self.panel.command({'command': 'on', 'target': 'another-light'})
        with self.assertRaises(ValueError):
            await self.panel.command({'command': 'toggle-all'})
        self.assertTrue((await self.panel.command({'command': 'up'}))['ok'])
        self.assertFalse((await self.panel.command({'command': 'off'}))['ok'])
        await until(lambda: not self.panel.busy)

    async def test_stale_status_blocks_commands_and_reconnect_does_not_write(self):
        self.read_failed = True
        with self.assertRaises(OSError):
            await self.panel.refresh()
        self.assertFalse(self.panel.snapshot()['ready'])
        self.assertFalse((await self.panel.command({'command': 'on'}))['ok'])
        self.read_failed = False
        await self.command('reconnect')
        await until(lambda: self.panel.snapshot()['ready'])
        self.assertEqual(self.panel.actual, {'on': True, 'brightness': 40})

    async def test_network_outage_recovers_without_writes(self):
        self.panel.recovery_task=asyncio.create_task(self.panel.recover())
        self.server.mode='offline'
        await until(lambda:not self.panel.snapshot()['ready'],10)
        self.assertFalse((await self.panel.command({'command':'up'}))['ok'])
        self.server.mode='normal'
        await until(lambda:self.panel.snapshot()['ready'],20)
        self.assertEqual(self.server.puts,0)
        # A whole-server outage can require a supervised reconnect. The contract
        # is restored readiness without replay, not preservation of a child PID.
        self.assertTrue(self.panel.host.ready.is_set())
        self.assertEqual(self.panel.host.auth_state,'authenticated')
    async def test_full_manager_restart_does_not_replay(self):
        await self.command('up');self.assertEqual(self.server.puts,1)
        await self.panel.close()
        await self.open_panel()
        await asyncio.sleep(2.5)
        self.assertEqual(self.server.puts,1);self.assertEqual(self.panel.actual['brightness'],45)
    async def test_slow_or_broken_read_never_writes(self):
        self.server.mode='malformed'
        self.assertTrue((await self.panel.command({'command':'up'}))['ok'])
        await until(lambda:not self.panel.busy,10)
        self.assertEqual(self.server.puts,0)
        self.server.mode='normal';await self.command('reconnect')
        self.assertTrue(self.panel.snapshot()['ready']);self.assertEqual(self.server.puts,0)
    async def test_plugin_negative_acknowledgement_allows_new_generic_input(self):
        # Exercise the real host with a child that sends protocol acknowledgements.
        service=copy.deepcopy(self.server.services[0]);service['uniqueId']=ID
        self.server.services.append(service)
        self.server.rejected_attempts=0;self.server.mode='rejectwrite'
        self.panel.busy=True
        self.assertFalse(await perform(self.panel,binding('toggle'),0))
        self.assertEqual(self.panel.host.completions['assigned'],'failed')
        self.assertFalse(self.panel.manual_recovery);self.assertEqual(self.server.rejected_attempts,1)
        self.assertEqual(self.server.puts,0)
        self.server.mode='normal';self.panel.busy=True
        self.assertTrue(await perform(self.panel,binding('toggle'),0))
        self.assertEqual(self.server.puts,1);self.assertEqual(self.server.rejected_attempts,1)
