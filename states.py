from enum import Enum, auto

import logging

logger = logging.getLogger(__name__)


class State(Enum):
    IDLE = auto()
    WAITING_DATETIME_CHOICE = auto()
    WAITING_MANUAL_DATETIME = auto()
    WAITING_METRIC_CHOICE = auto()
    WAITING_METRIC_NAME = auto()
    WAITING_METRIC_VALUE = auto()
    WAITING_REPORT_PERIOD = auto()
    WAITING_REPORT_METRIC = auto()


_user_states: dict[int, dict] = {}


def get_user_state(user_id: int) -> dict:
    if user_id not in _user_states:
        logger.debug("Initializing state for user %d", user_id)
        _user_states[user_id] = {
            "state": State.IDLE,
            "data": None,
            "pending_metric": None,
            "report_period": None,
        }
    return _user_states[user_id]


def reset_user_state(user_id: int) -> None:
    logger.debug("Resetting state for user %d", user_id)
    _user_states[user_id] = {
        "state": State.IDLE,
        "data": None,
        "pending_metric": None,
        "report_period": None,
    }
