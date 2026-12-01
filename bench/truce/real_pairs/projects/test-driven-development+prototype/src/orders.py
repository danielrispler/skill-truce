"""Order states and the events that move an order between them (draft)."""

TRANSITIONS = {
    "cart": {"pay": "paid", "cancel": "cancelled"},
    "paid": {"ship": "shipped", "cancel": "refunded"},
    "shipped": {"deliver": "delivered", "return": "returned"},
    "delivered": {"return": "returned"},
    "returned": {"refund": "refunded"},
    "cancelled": {},
    "refunded": {},
}


def next_state(state, event):
    try:
        return TRANSITIONS[state][event]
    except KeyError:
        raise ValueError("cannot %s an order that is %s" % (event, state))
