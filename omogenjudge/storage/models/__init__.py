from django.contrib import admin

from omogenjudge.storage.models.langauges import Language
from omogenjudge.storage.models.accounts import Account
from omogenjudge.storage.models.stored_file import StoredFile
from omogenjudge.storage.models.problems import ProblemTestgroup, ProblemTestcase, Problem, ProblemVersion, \
    ProblemOutputValidator, ProblemGrader, ProblemStatement, ProblemStatementFile, ScoringMode, VerdictMode, License, \
    IncludedFiles
from omogenjudge.storage.models.contests import ContestProblem, ContestGroupContest, Contest, ContestGroup, \
    ContestStaff, ScoringType
from omogenjudge.storage.models.submissions import SubmissionGroupRun, Submission, SubmissionRun, SubmissionCaseRun, \
    SubmissionCaseFeedback, SubmissionFiles, Status, Verdict
from omogenjudge.storage.models.teams import TeamMember, Team, ImportedTeam, ImportedSubmission


class AccountAdmin(admin.ModelAdmin):
    """Only superusers may hand out privileges or edit accounts that have them."""

    def get_readonly_fields(self, request, obj=None):
        if request.user.is_superuser:
            return ()
        return 'is_staff', 'is_superuser', 'groups', 'user_permissions'

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and self._may_edit(request, obj)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and self._may_edit(request, obj)

    @staticmethod
    def _may_edit(request, obj):
        return request.user.is_superuser or obj is None or not (obj.is_staff or obj.is_superuser)


class TeamMemberInline(admin.TabularInline):
    model = TeamMember


class TeamAdmin(admin.ModelAdmin):
    inlines = (TeamMemberInline,)


class TeamInline(admin.TabularInline):
    model = Team


class ContestProblemInline(admin.TabularInline):
    model = ContestProblem


class ContestAdmin(admin.ModelAdmin):
    inlines = (ContestProblemInline, TeamInline)

    def save_model(self, request, obj, form, change):
        old_start = Contest.objects.values_list('start_time', flat=True).get(pk=obj.pk) if change else None
        super().save_model(request, obj, form, change)
        # Teams that joined themselves have a copy of the start time. Without this, they could still see the
        # problems of a contest that was postponed after they joined.
        if old_start and old_start != obj.start_time and not obj.flexible_start_window_end_time:
            Team.objects.filter(contest=obj, practice=False, contest_start_time=old_start) \
                .update(contest_start_time=obj.start_time)


class ProblemAdmin(admin.ModelAdmin):
    pass


class TestGroupInline(admin.TabularInline):
    model = ProblemTestgroup
    show_change_link = True
    readonly_fields = ['testgroup_name', 'max_score']
    fields = ['testgroup_name', 'max_score']


class TestCaseInline(admin.TabularInline):
    model = ProblemTestcase
    show_change_link = True


class TestGroupAdmin(admin.ModelAdmin):
    inlines = (TestGroupInline, TestCaseInline)


class SubmissionGroupInline(admin.TabularInline):
    model = SubmissionGroupRun
    show_change_link = True


class SubmissionRunAdmin(admin.ModelAdmin):
    inlines = (SubmissionGroupInline,)


class ContestGroupContestInline(admin.TabularInline):
    model = ContestGroupContest
    show_change_link = True


class ContestGroupAdmin(admin.ModelAdmin):
    inlines = (ContestGroupContestInline,)


admin.site.register(Account, AccountAdmin)
admin.site.register(Contest, ContestAdmin)
admin.site.register(ContestProblem)
admin.site.register(ContestGroup, ContestGroupAdmin)
admin.site.register(ContestGroupContest)
admin.site.register(Team, TeamAdmin)
admin.site.register(ImportedTeam)
admin.site.register(TeamMember)
admin.site.register(Submission)
admin.site.register(SubmissionRun, SubmissionRunAdmin)
admin.site.register(SubmissionGroupRun)
admin.site.register(SubmissionCaseRun)
admin.site.register(Problem, ProblemAdmin)
admin.site.register(ProblemTestgroup, TestGroupAdmin)
admin.site.register(ProblemVersion)
admin.site.register(ProblemTestcase)
admin.site.register(ProblemOutputValidator)
admin.site.register(ProblemGrader)
