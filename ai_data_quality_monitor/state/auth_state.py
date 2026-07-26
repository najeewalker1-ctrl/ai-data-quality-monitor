"""Google Sign-In, extending reflex-google-auth's GoogleAuthState.

`GoogleAuthState.tokeninfo["sub"]` is the stable Google user id (verified by
reading reflex_google_auth/state.py directly). We don't override `on_success`
(the button's default event chain targets `GoogleAuthState.on_success`
specifically, not a subclass override, since Reflex resolves that symbolic
reference to the class it was declared on) -- instead, `ensure_user` is called
via `on_load` on every protected page, idempotently upserting the User row.
Cheap enough at demo scale, and avoids depending on event-chain override
semantics that aren't documented.
"""

import reflex as rx
from reflex_google_auth import GoogleAuthState

from ai_data_quality_monitor.models import User


class AppAuthState(GoogleAuthState):
    @rx.event
    def ensure_user(self):
        if not self.token_is_valid:
            return
        sub = self.tokeninfo.get("sub")
        if not sub:
            return
        with rx.session() as session:
            existing = session.get(User, sub)
            if existing is None:
                session.add(
                    User(
                        id=sub,
                        email=self.tokeninfo.get("email", ""),
                        name=self.tokeninfo.get("name", ""),
                    )
                )
                session.commit()
