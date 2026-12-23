from typing import Iterable, Optional, Union

from django.contrib.auth.models import AnonymousUser

from omogenjudge.contests.contest_times import contest_has_started_for_team
from omogenjudge.storage.models import Account, Contest, Team


def team_can_view_problems(contest: Contest, team: Optional[Team]) -> bool:
    if not contest.published:
        return False
    return contest_has_started_for_team(contest, team)


def viewable_contests(contests: Iterable[Contest], user: Union[AnonymousUser, Account]) -> list[Contest]:
    """The contests whose problems the user may currently see."""
    contests = list(contests)
    if user.is_superuser:
        return contests
    teams: dict[int, Team] = {}
    if user.is_authenticated:
        teams = {team.contest_id: team
                 for team in Team.objects.filter(contest__in=contests, teammember__account_id=user.account_id)}
    return [contest for contest in contests if team_can_view_problems(contest, teams.get(contest.contest_id))]


def can_view_contest_problems(contest: Contest, user: Union[AnonymousUser, Account]) -> bool:
    return bool(viewable_contests([contest], user))
