from organon.planner.model import ParamNote

OPTIMIZER_NOT_INSTALLED = "optimizer_not_installed"
INSTALL_COMMAND = 'pip install -e ".[optimizer]"'


def param_note(
    review_count: int, min_reviews: int, optimizer_available: bool
) -> ParamNote | None:
    if review_count < min_reviews or optimizer_available:
        return None
    return ParamNote(
        reason=OPTIMIZER_NOT_INSTALLED,
        review_count=review_count,
        install_command=INSTALL_COMMAND,
    )
