from field_service_split import Assignment, WorkOrder, assign_work_order


class FakeClient:
    def __init__(self):
        self.calls = []

    def get_user(self, user_id):
        self.calls.append(("user", user_id))
        return {"id": "user-17", "name": "Mina"}

    def get_flag_value(self, key, user_id):
        self.calls.append(("flag", key, user_id))
        return {"variant": "guided-photo-review"}


def test_photo_follow_up_uses_resolved_user_for_stable_bucket():
    client = FakeClient()
    order = WorkOrder("wo-7", "submitted-user", 3, "dispatched", True)

    result = assign_work_order(client, order, "field-service-photo-follow-up")

    assert result == Assignment("user-17", "guided-photo-review", "creator-follow-up")
    assert client.calls == [
        ("user", "submitted-user"),
        ("flag", "field-service-photo-follow-up", "user-17"),
    ]
