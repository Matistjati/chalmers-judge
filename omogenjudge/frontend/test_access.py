import datetime

from django.db import connection
from django.test import TestCase
from django.utils import timezone

from omogenjudge.storage.models import Account, Contest, ContestGroup, ContestGroupContest, ContestProblem, \
    IncludedFiles, Language, License, Problem, ProblemStatement, ProblemStatementFile, ProblemTestgroup, \
    ProblemVersion, ScoringMode, ScoringType, Status, StoredFile, Submission, SubmissionRun, Team, TeamMember, \
    Verdict, VerdictMode

HOUR = datetime.timedelta(hours=1)


class AccessTest(TestCase):
    """Problems must stay hidden until the viewer may see them in some contest."""

    def setUp(self):
        self.now = timezone.now()
        self.next_id = 1000
        self.group = ContestGroup.objects.create(name='Group', short_name='group')
        self.user = self._account('user')
        self.admin = self._account('admin', is_superuser=True)
        self.old = self._problem('oldproblem')
        self.new = self._problem('newproblem')
        self.past = self._contest('past', [self.old], start_time=self.now - 50 * HOUR)
        self.future = self._contest('future', [self.old, self.new], start_time=self.now + HOUR)
        self.submission = self._submission(self.user, self.old)

    def _account(self, name, **kwargs):
        return Account.objects.create(username=name, full_name=name, email=name + '@example.com', **kwargs)

    def _id(self):
        self.next_id += 1
        return self.next_id

    def _problem(self, name):
        pk = self._id()
        # The rows refer to each other; the foreign keys are only checked at the end of the transaction.
        Problem(problem_id=pk, short_name=name, author=['Author'], source='Source', license=License.CC0,
                current_version_id=pk).save(force_insert=True)
        ProblemVersion(problem_version_id=pk, problem_id=pk, root_group_id=pk, time_limit_ms=1000,
                       memory_limit_mib=100, included_files=IncludedFiles({}), scoring=False,
                       interactive=False).save(force_insert=True)
        ProblemTestgroup(problem_testgroup_id=pk, problem_version_id=pk, testgroup_name='data/secret', max_score=1,
                         break_on_reject=False, output_validator_flags=[], scoring_mode=ScoringMode.SUM,
                         verdict_mode=VerdictMode.WORST_ERROR, accept_if_any_accepted=False, ignore_sample=False,
                         grader_flags=[], custom_grading=False).save(force_insert=True)
        problem = Problem.objects.get(pk=pk)
        ProblemStatement.objects.create(problem=problem, language='en', title='Title of ' + name, html='Statement')
        file, _ = StoredFile.objects.get_or_create(file_hash='hash', defaults={'file_contents': b'secret'})
        for path, attachment in (('en/index.html', False), ('en/image.png', False), ('data.zip', True)):
            ProblemStatementFile.objects.create(problem=problem, file_path=path, statement_file=file,
                                                attachment=attachment)
        return problem

    def _contest(self, name, problems, **kwargs):
        contest = Contest.objects.create(**{
            'title': name, 'short_name': name, 'duration': 5 * HOUR, 'published': True, 'allow_registration': True,
            'scoring_type': ScoringType.BINARY_WITH_PENALTY, **kwargs})
        for label, problem in zip('ABC', problems):
            ContestProblem.objects.create(contest=contest, problem=problem, label=label)
        ContestGroupContest.objects.create(contest=contest, contest_group=self.group, label=name)
        return contest

    def _submission(self, account, problem):
        pk = self._id()
        Submission(submission_id=pk, account=account, problem=problem, language=Language.PYTHON3,
                   submission_files={'files': {}}, current_run_id=pk).save(force_insert=True)
        SubmissionRun(submission_run_id=pk, submission_id=pk, problem_version_id=problem.current_version_id,
                      status=Status.DONE, verdict=Verdict.AC, score=1).save(force_insert=True)
        return Submission.objects.get(pk=pk)

    def _status(self, path, user=None):
        self.client.logout()
        if user:
            self.client.force_login(user)
        return self.client.get(path).status_code

    def _assert_files(self, status, problem, user=None):
        for path in ('img/en/index.html', 'img/en/image.png', 'attachment/data.zip', 'attachment/en/index.html'):
            with self.subTest(path=path, user=user and user.username):
                self.assertEqual(status, self._status(f'/problems/{problem.short_name}/{path}', user))

    def test_constraints(self):
        connection.check_constraints()

    def test_files_of_hidden_problems(self):
        for user in (None, self.user):
            self._assert_files(404, self.new, user)
        self._assert_files(200, self.new, self.admin)

    def test_files_of_problem_without_contest(self):
        self._assert_files(404, self._problem('unused'), self.user)

    def test_files_in_unpublished_contest(self):
        problem = self._problem('unpublished')
        self._contest('unpublished', [problem], start_time=self.now - HOUR, published=False)
        self._assert_files(404, problem, self.user)

    def test_files_of_visible_problems(self):
        # Also in the future contest, but already public through the past one.
        self._assert_files(200, self.old)
        self.assertEqual(404, self._status('/problems/oldproblem/img/en/missing.png'))
        self.assertIn('private', self.client.get('/problems/oldproblem/img/en/image.png')['Cache-Control'])

    def test_flexible_start(self):
        problem = self._problem('flexible')
        contest = self._contest('flexible', [problem], start_time=self.now - HOUR,
                                flexible_start_window_end_time=self.now + HOUR)
        self._assert_files(404, problem, self.user)
        self.assertNotContains(self.client.get('/problems/'), 'flexible')
        TeamMember.objects.create(account=self.user, team=Team.objects.create(
            contest=contest, contest_start_time=self.now))
        self._assert_files(200, problem, self.user)
        self.assertContains(self.client.get('/problems/'), 'Title of flexible')
        self._assert_files(404, problem)

    def test_problem_list(self):
        for user in (None, self.user):
            self._status('/', user)
            response = self.client.get('/problems/')
            self.assertContains(response, '/contests/past/problems/oldproblem')
            self.assertNotContains(response, 'newproblem')
            self.assertNotContains(response, '/contests/future')

    def test_problem_page(self):
        for path in ('newproblem', 'newproblem/en', 'newproblem/zz', 'missing', 'missing/zz'):
            for contest in ('past', 'future'):
                with self.subTest(path=path, contest=contest):
                    self.assertEqual(404, self._status(f'/contests/{contest}/problems/{path}', self.user))
        self.assertEqual(200, self._status('/contests/past/problems/oldproblem'))
        self.assertRedirects(self.client.get('/contests/past/problems/oldproblem/zz'),
                             '/contests/past/problems/oldproblem')

    def test_problem_page_without_statement(self):
        self.old.statements.all().delete()
        self.assertEqual(404, self._status('/contests/past/problems/oldproblem'))

    def test_own_submissions_do_not_reveal_reused_problems(self):
        sub_id = self.submission.submission_id
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get('/contests/future/submissions/my'), 'oldproblem')
        self.assertContains(self.client.get('/contests/past/submissions/my'), 'oldproblem')
        self.assertEqual(404, self._status(f'/contests/future/submissions/{sub_id}', self.user))
        self.assertEqual(200, self._status(f'/contests/past/submissions/{sub_id}', self.user))
        self.assertEqual(404, self._status(f'/contests/past/submissions/{sub_id}', self._account('other')))
        self.assertEqual(404, self._status('/contests/past/submissions/999999', self.user))

    def test_counts(self):
        self.client.force_login(self.user)
        response = self.client.get('/archive/group')
        self.assertContains(response, '1/1 solved', count=1)
        self.assertNotContains(response, '/2 solved')
        self.assertContains(self.client.get('/archive/'), '1/1 solved')
        self.assertContains(self.client.get('/leaderboard/'), 'out of the 1 problem')

    def test_postponing_contest_moves_joined_teams(self):
        running = self._contest('running', [self.new], start_time=self.now - HOUR)
        self.client.force_login(self.user)
        self.client.post('/contests/running/register', {'type': 'ongoing'})
        self.assertEqual(200, self._status('/contests/running/problems/newproblem', self.user))
        self.admin.is_staff = True
        self.admin.save()
        self.client.force_login(self.admin)
        local_start = timezone.localtime(self.now + HOUR)
        response = self.client.post(f'/admin/storage/contest/{running.pk}/change/', {
            'short_name': 'running', 'title': 'running', 'published': 'on', 'duration': '5:00:00', 'try_penalty': 20,
            'scoring_type': ScoringType.BINARY_WITH_PENALTY.value,
            'start_time_0': local_start.date().isoformat(), 'start_time_1': local_start.strftime('%H:%M:%S'),
            'contestproblem_set-TOTAL_FORMS': 0, 'contestproblem_set-INITIAL_FORMS': 0,
            'team_set-TOTAL_FORMS': 0, 'team_set-INITIAL_FORMS': 0,
        })
        self.assertEqual(302, response.status_code, getattr(response, 'context_data', {}).get('errors'))
        self.assertEqual(404, self._status('/contests/running/problems/newproblem', self.user))
