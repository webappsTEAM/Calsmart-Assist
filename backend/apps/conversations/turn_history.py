"""Logical FIFO history for queued turns, with legacy timestamp fallback."""
from django.db.models import Q
from apps.conversations.models import ConversationMessage, QueuedMessage


def turn_history(conversation, current_message):
    current = QueuedMessage.objects.filter(conversation=conversation, user_message=current_message).order_by('sequence_number').first()
    if current is None:
        return list(ConversationMessage.objects.filter(conversation=conversation, is_active=True,
                    created_at__lte=current_message.created_at).order_by('created_at', 'id'))

    queued = list(QueuedMessage.objects.filter(conversation=conversation).select_related('user_message', 'assistant_message'))
    prior_ids = set()
    later_ids = set()
    order = {}
    prior_users = {}
    for item in queued:
        if not item.user_message_id:
            continue
        anchor = item.user_message.created_at
        if item.sequence_number < current.sequence_number:
            prior_users[str(item.user_message_id)] = (anchor, item.sequence_number, 1)
        for message_id, role_order in ((item.user_message_id, 0), (item.assistant_message_id, 1)):
            if message_id is None:
                continue
            if item.sequence_number < current.sequence_number or (item.id == current.id and role_order == 0):
                order[message_id] = (anchor, item.sequence_number, role_order)
                prior_ids.add(message_id)
            else:
                later_ids.add(message_id)
    # Some legacy responses carry the originating user in metadata but lack
    # a QueuedMessage.assistant_message link.
    if prior_users:
        linked = ConversationMessage.objects.filter(
            conversation=conversation, role='assistant', is_active=True,
            metadata__user_message_id__in=tuple(prior_users),
        )
        for message in linked:
            if message.id not in later_ids:
                order[message.id] = prior_users[str(message.metadata['user_message_id'])]
                prior_ids.add(message.id)
    messages = list(ConversationMessage.objects.filter(conversation=conversation, is_active=True)
                    .filter(Q(created_at__lte=current_message.created_at) | Q(id__in=prior_ids))
                    .exclude(id__in=later_ids))
    messages.sort(key=lambda message: (*order.get(message.id, (message.created_at, 0, 0)), message.created_at, str(message.id)))
    return messages
