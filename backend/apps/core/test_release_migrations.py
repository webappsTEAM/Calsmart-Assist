"""Release migration data preservation (conversations 0005, staff 0008).

Rows written at the previous release schema must survive the forward
migration with safe defaults, and the reverse migration must keep them.
Runs on SQLite and on PostgreSQL (DATABASE_URL).
"""
import uuid

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone

PREVIOUS = [('conversations', '0004_queuedmessage_dead_lettered_at_and_more'), ('staff', '0007_queueworkerheartbeat_kioskconfig_brand_name_and_more')]
RELEASE = [('conversations', '0005_queuedmessage_lease_fencing'), ('staff', '0008_aiquotareservation')]


class ReleaseMigrationDataPreservationTests(TransactionTestCase):
    def migrate(self, targets):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        pinned = {app for app, _ in targets}
        targets = list(targets) + [node for node in executor.loader.graph.leaf_nodes() if node[0] not in pinned]
        executor.migrate(targets)
        executor = MigrationExecutor(connection)
        return executor.loader.project_state(targets).apps

    def tearDown(self):
        self.migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())

    def test_m01_previous_release_rows_survive_forward_and_reverse_migration(self):
        old = self.migrate(PREVIOUS)
        Visitor = old.get_model('visitors', 'Visitor')
        Conversation = old.get_model('conversations', 'Conversation')
        QueuedMessage = old.get_model('conversations', 'QueuedMessage')
        ApiLimitConfig = old.get_model('staff', 'ApiLimitConfig')
        visitor = Visitor.objects.create(id=uuid.uuid4(), full_name='Migration visitor', company_name='Example')
        conv = Conversation.objects.create(id=uuid.uuid4(), visitor=visitor)
        queued = QueuedMessage.objects.create(id=uuid.uuid4(), conversation=conv, visitor=visitor,
                                              content='Pending before upgrade', status='pending',
                                              sequence_number=1, created_at=timezone.now())
        ApiLimitConfig.objects.create(id=uuid.uuid4(), provider='gemini', total_quota=500, used_requests=120,
                                      per_session_limit=7, per_visitor_limit=9)

        new = self.migrate(RELEASE)
        upgraded = new.get_model('conversations', 'QueuedMessage').objects.get(pk=queued.pk)
        self.assertEqual((upgraded.content, upgraded.status), ('Pending before upgrade', 'pending'))
        self.assertEqual((upgraded.fencing_generation, upgraded.lease_token, upgraded.heartbeat_at), (0, '', None))
        limits = new.get_model('staff', 'ApiLimitConfig').objects.get(provider='gemini')
        self.assertEqual((limits.total_quota, limits.used_requests, limits.per_session_limit, limits.per_visitor_limit),
                         (500, 120, 7, 9))
        Reservation = new.get_model('staff', 'AiQuotaReservation')
        self.assertEqual(Reservation.objects.count(), 0)  # no backfill: admission starts from recorded usage
        Reservation.objects.create(id=uuid.uuid4(), request_key='gen:migration', visitor_id=visitor.pk)

        rolled_back = self.migrate(PREVIOUS)
        self.assertEqual(rolled_back.get_model('conversations', 'QueuedMessage').objects.get(pk=queued.pk).content,
                         'Pending before upgrade')
        self.assertEqual(rolled_back.get_model('staff', 'ApiLimitConfig').objects.get(provider='gemini').used_requests,
                         120)
        self.assertNotIn('staff_aiquotareservation', connection.introspection.table_names())
