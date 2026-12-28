"""Read the model's choice; the game engine validates the final action."""

import json
import re


def fallback_action(owed):
    return 'check' if owed == 0 else 'fold'


def parse_decision(answer, legal_actions, owed):
    match = re.search(r'\{[^{}]*\}', answer, re.S)
    data = json.loads(match.group(0) if match else answer)
    if isinstance(data, dict) and data.get('action') in legal_actions:
        return data['action'], data.get('amount'), False
    return fallback_action(owed), None, True
