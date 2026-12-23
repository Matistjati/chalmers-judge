from omogenjudge.contests.permissions import can_view_contest_problems, viewable_contests
from omogenjudge.problems.lookup import contest_problems
from omogenjudge.storage.models import Contest, Problem
from omogenjudge.teams.lookup import contest_team_for_user
from omogenjudge.util.request_global import current_request


def can_view_problem(problem: Problem) -> bool:
    request = current_request()
    user = request.user
    if user.is_superuser:
        return True
    contest = request.contest
    if not contest:
        return False
    cproblems = contest_problems(contest)
    if not any(problem.problem_id == contest_problem.problem_id for contest_problem in cproblems):
        return False
    return can_view_contest_problems(contest, user)


def can_view_problem_in_any_contest(problem: Problem) -> bool:
    """For URLs that do not say which contest the problem is viewed through, such as statement images."""
    user = current_request().user
    if user.is_superuser:
        return True
    return bool(viewable_contests(Contest.objects.filter(contestproblem__problem=problem, published=True), user))


def can_submit_in_contest(contest: Contest) -> bool:
    request = current_request()
    user = request.user
    if user.is_superuser:
        return True
    return contest_team_for_user(contest, user) is not None
