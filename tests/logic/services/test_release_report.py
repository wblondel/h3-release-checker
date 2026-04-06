from app.logic.services.release_report import ReleaseReportGenerator, ReportContext


def test_release_report_generator_empty_issues():
    """Test what happens when no out-of-sync or error packages are provided."""
    context = ReportContext(
        jira_release_tickets=[],
        tickets_from_psrv_release=[],
        jira_release_tickets_ids=[],
        psrv_release_info={"tickets": []},
        psrv_disabled_crs=[],
        known_packages=["H3_CORE"],
        next_release_name="2026.1",
    )
    generator = ReleaseReportGenerator("H3")
    table, summaries = generator.generate_tickets_summary(context)

    assert len(summaries) == 0
    # No rows in the table
    assert "ID" in table.get_string()
