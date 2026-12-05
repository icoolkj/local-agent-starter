"""Human approval gate for extra tools (adapted from the three-layers
reference pack).

The gate only records decisions; it never approves anything by itself.
The agent loop asks the user (interactive mode, or when
AGENT_CONFIRM_EXTRA_TOOLS=1) and records the answer here. A tool call
may run only after may_execute() is true for its approval id.
"""
import uuid


class ApprovalGate:
    def __init__(self):
        self.pending = {}

    def request(self, action, payload):
        aid = uuid.uuid4().hex[:8]
        self.pending[aid] = {'action': action, 'payload': payload, 'status': 'pending'}
        return aid

    def decide(self, approval_id, approved):
        item = self.pending.get(approval_id)
        if not item or item['status'] != 'pending':
            raise ValueError('unknown or already decided approval')
        item['status'] = 'approved' if approved else 'rejected'
        return dict(item)

    def may_execute(self, approval_id):
        return self.pending.get(approval_id, {}).get('status') == 'approved'
