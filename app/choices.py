"""Bind an offered option to one question without storing visitor messages."""

import hmac
import json
import secrets

from app.access import Profile

# The local pilot runs a single process. Restarting invalidates open options.
_KEY = secrets.token_bytes(32)


def choice_token(
    profile: Profile, question: str, language: str, snapshot_id, slug: str
):
    scope = profile.project.scope
    context = [
        scope.tenant_id,
        scope.project_id,
        profile.revision,
        str(snapshot_id),
        question.strip(),
        language,
        slug,
    ]
    return hmac.digest(_KEY, json.dumps(context).encode(), "sha256").hex()
