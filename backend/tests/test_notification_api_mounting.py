from invoicetruth.api.app import create_app


def test_notification_search_and_dashboard_routes_are_mounted() -> None:
    paths = create_app().openapi()["paths"]

    assert "/api/v1/notifications" in paths
    assert "/api/v1/notifications/unread-count" in paths
    assert "/api/v1/notifications/read-all" in paths
    assert "/api/v1/notifications/preferences" in paths
    assert "/api/v1/notifications/preferences/{channel}/{category}" in paths
    assert "/api/v1/organizations/{organization_id}/dashboard/preferences" in paths
    assert "/api/v1/organizations/{organization_id}/dashboard/metrics/payment-trend" in paths
    assert "/api/v1/search" in paths
