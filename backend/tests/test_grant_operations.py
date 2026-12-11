import pytest
from app.models.api import GrantView
from app.models.errors import ApplicationError
from app.operations.grants import GrantOperations


def test_inactive_grant_is_rejected_before_job_enqueue():
    class Store:
        def owned(self, owner_id, grant_id):
            return GrantView(
                id="g",
                connection_id="c",
                name="Source",
                connector="demo",
                active=False,
                selected=True,
                generation=1,
            )

    operations = GrantOperations(Store(), None)
    with pytest.raises(ApplicationError) as error:
        operations.sync("u", "g")
    assert error.value.status == 409


def test_non_demo_source_is_gated_without_repository_access():
    with pytest.raises(ApplicationError) as error:
        GrantOperations(None, None).authorize("u", "google_drive")
    assert error.value.status == 409
