"""Tes endpoint progres belajar dan hasil kuis."""

from __future__ import annotations

import pytest


def test_learning_is_available_in_every_mode(client, csrf_headers, mode_b):
    assert client.get("/api/learning/progress").status_code == 200

    put = client.put(
        "/api/learning/progress/level-1-ip",
        json={"level": 1, "status": "in_progress"},
        headers=csrf_headers,
    )
    assert put.status_code == 200

    switch_c = client.post(
        "/api/mode",
        json={"mode": "C", "confirmation": "SIMULASI TERISOLASI"},
        headers=csrf_headers,
    )
    assert switch_c.status_code == 200
    assert client.get("/api/learning/progress").status_code == 200
    assert client.get("/api/learning/quiz-results").status_code == 200


def test_progress_upsert_completion_lifecycle(client, csrf_headers):
    key = "level-1-ip-address"

    started = client.put(
        f"/api/learning/progress/{key}",
        json={"level": 1, "status": "in_progress"},
        headers=csrf_headers,
    )
    assert started.status_code == 200
    data = started.get_json()["data"]
    assert data["lesson_key"] == key
    assert data["level"] == 1
    assert data["status"] == "in_progress"
    assert data["completed"] is False
    assert data["completed_at"] is None

    completed = client.put(
        f"/api/learning/progress/{key}",
        json={"level": 1, "status": "completed"},
        headers=csrf_headers,
    ).get_json()["data"]
    assert completed["status"] == "completed"
    assert completed["completed"] is True
    assert completed["completed_at"] is not None
    completed_at = completed["completed_at"]

    repeated = client.put(
        f"/api/learning/progress/{key}",
        json={"level": 1, "status": "completed"},
        headers=csrf_headers,
    ).get_json()["data"]
    assert repeated["completed_at"] == completed_at

    reopened = client.put(
        f"/api/learning/progress/{key}",
        json={"level": 1, "status": "in_progress"},
        headers=csrf_headers,
    ).get_json()["data"]
    assert reopened["completed"] is False
    assert reopened["completed_at"] is None

    recompleted = client.put(
        f"/api/learning/progress/{key}",
        json={"level": 1, "status": "completed"},
        headers=csrf_headers,
    ).get_json()["data"]
    assert recompleted["completed"] is True
    assert recompleted["completed_at"] is not None
    assert client.get("/api/learning/progress").get_json()["meta"]["total"] == 1


@pytest.mark.parametrize(
    ("lesson_key", "payload", "field"),
    [
        ("BadSlug", {"level": 1, "status": "completed"}, "lesson_key"),
        ("a", {"level": 1, "status": "completed"}, "lesson_key"),
        ("level-1-ok", {"level": 0, "status": "completed"}, "level"),
        ("level-1-ok", {"level": 6, "status": "completed"}, "level"),
        ("level-1-ok", {"level": "1", "status": "completed"}, "level"),
        ("level-1-ok", {"level": True, "status": "completed"}, "level"),
        ("level-1-ok", {"level": 1, "status": "done"}, "status"),
        ("level-1-ok", {"level": 1}, "status"),
        ("level-1-ok", {"status": "completed"}, "level"),
        ("level-1-ok", {"level": 1, "status": "completed", "extra": 1}, "extra"),
        ("level-1-ok", {}, "level"),
    ],
)
def test_progress_validation_errors(
    client, csrf_headers, lesson_key, payload, field
):
    response = client.put(
        f"/api/learning/progress/{lesson_key}",
        json=payload,
        headers=csrf_headers,
    )
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]
    assert client.get("/api/learning/progress").get_json()["meta"]["total"] == 0


def _seed_progress(client, headers):
    entries = [
        ("level-2-subnet", 2, "completed"),
        ("level-1-ip", 1, "in_progress"),
        ("level-1-dns", 1, "completed"),
    ]
    for key, level, status in entries:
        response = client.put(
            f"/api/learning/progress/{key}",
            json={"level": level, "status": status},
            headers=headers,
        )
        assert response.status_code == 200


def test_progress_list_filters_ordering_and_pagination(client, csrf_headers):
    _seed_progress(client, csrf_headers)

    all_items = client.get("/api/learning/progress").get_json()
    assert [item["lesson_key"] for item in all_items["data"]] == [
        "level-1-dns",
        "level-1-ip",
        "level-2-subnet",
    ]
    assert all_items["meta"]["total"] == 3

    level_one = client.get("/api/learning/progress?level=1").get_json()
    assert [item["lesson_key"] for item in level_one["data"]] == [
        "level-1-dns",
        "level-1-ip",
    ]
    assert level_one["meta"]["total"] == 2

    completed = client.get("/api/learning/progress?status=completed").get_json()
    assert [item["lesson_key"] for item in completed["data"]] == [
        "level-1-dns",
        "level-2-subnet",
    ]

    combined = client.get(
        "/api/learning/progress?level=1&status=completed"
    ).get_json()
    assert [item["lesson_key"] for item in combined["data"]] == ["level-1-dns"]
    assert combined["meta"]["total"] == 1

    page = client.get("/api/learning/progress?limit=1&offset=1").get_json()
    assert [item["lesson_key"] for item in page["data"]] == ["level-1-ip"]
    assert page["meta"] == {"count": 1, "total": 3, "limit": 1, "offset": 1}


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("level=0", "level"),
        ("level=6", "level"),
        ("level=abc", "level"),
        ("status=done", "status"),
        ("limit=0", "limit"),
        ("offset=-1", "offset"),
    ],
)
def test_progress_list_rejects_invalid_query(client, query, field):
    response = client.get(f"/api/learning/progress?{query}")
    assert response.status_code == 422
    assert field in response.get_json()["error"]["fields"]


def test_delete_progress_and_errors(client, csrf_headers):
    _seed_progress(client, csrf_headers)

    deleted = client.delete(
        "/api/learning/progress/level-1-ip", headers=csrf_headers
    )
    assert deleted.status_code == 200
    assert deleted.get_json()["data"] == {
        "lesson_key": "level-1-ip",
        "deleted": True,
    }
    assert client.get("/api/learning/progress").get_json()["meta"]["total"] == 2

    again = client.delete(
        "/api/learning/progress/level-1-ip", headers=csrf_headers
    )
    assert again.status_code == 404
    assert again.get_json()["error"]["code"] == "progress_not_found"

    invalid = client.delete("/api/learning/progress/BadSlug", headers=csrf_headers)
    assert invalid.status_code == 422
    assert "lesson_key" in invalid.get_json()["error"]["fields"]


@pytest.mark.parametrize(
    ("correct", "total", "expected_score", "passed"),
    [
        (3, 4, 75, True),
        (2, 3, 67, False),
        (7, 10, 70, True),
        (69, 100, 69, False),
        (0, 5, 0, False),
        (1, 1, 100, True),
        (1, 8, 13, False),
    ],
)
def test_quiz_result_score_and_pass_status_are_computed_by_server(
    client, csrf_headers, correct, total, expected_score, passed
):
    response = client.post(
        "/api/learning/quiz-results",
        json={
            "quiz_key": "quiz-level-1",
            "lesson_key": "level-1-ip",
            "level": 1,
            "correct_count": correct,
            "total_count": total,
        },
        headers=csrf_headers,
    )
    assert response.status_code == 201
    data = response.get_json()["data"]
    assert data["quiz_key"] == "quiz-level-1"
    assert data["lesson_key"] == "level-1-ip"
    assert data["level"] == 1
    assert data["correct_count"] == correct
    assert data["total_count"] == total
    assert data["score"] == expected_score
    assert data["passed"] is passed
    assert data["pass_score"] == 70
    assert data["created_at"].endswith("Z")


def test_quiz_result_without_lesson_key(client, csrf_headers):
    response = client.post(
        "/api/learning/quiz-results",
        json={
            "quiz_key": "quiz-level-2",
            "level": 2,
            "correct_count": 4,
            "total_count": 5,
        },
        headers=csrf_headers,
    )
    assert response.status_code == 201
    data = response.get_json()["data"]
    assert data["lesson_key"] is None
    assert data["score"] == 80
    assert data["passed"] is True


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"level": 1, "correct_count": 3, "total_count": 4}, "quiz_key"),
        ({"quiz_key": "Bad Key!", "level": 1, "correct_count": 1, "total_count": 4}, "quiz_key"),
        ({"quiz_key": "a", "level": 1, "correct_count": 1, "total_count": 4}, "quiz_key"),
        ({"quiz_key": 123, "level": 1, "correct_count": 1, "total_count": 4}, "quiz_key"),
        ({"quiz_key": "quiz-a", "lesson_key": "Bad Key!", "level": 1, "correct_count": 1, "total_count": 4}, "lesson_key"),
        ({"quiz_key": "quiz-a", "level": 0, "correct_count": 1, "total_count": 4}, "level"),
        ({"quiz_key": "quiz-a", "level": 6, "correct_count": 1, "total_count": 4}, "level"),
        ({"quiz_key": "quiz-a", "level": "1", "correct_count": 1, "total_count": 4}, "level"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": 1, "total_count": 0}, "total_count"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": 1, "total_count": 101}, "total_count"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": 1}, "total_count"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": 1, "total_count": 4, "score": 100}, "score"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": -1, "total_count": 4}, "correct_count"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": 4, "total_count": 4, "passed": True}, "passed"),
        ({"quiz_key": "quiz-a", "level": 1, "total_count": 4}, "correct_count"),
        ({"quiz_key": "quiz-a", "level": 1, "correct_count": 5, "total_count": 4}, "correct_count"),
    ],
)
def test_quiz_result_validation_errors(client, csrf_headers, payload, field):
    response = client.post(
        "/api/learning/quiz-results", json=payload, headers=csrf_headers
    )
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]
    assert client.get("/api/learning/quiz-results").get_json()["meta"]["total"] == 0


def _post_quiz(client, headers, quiz_key, level, correct, total):
    response = client.post(
        "/api/learning/quiz-results",
        json={
            "quiz_key": quiz_key,
            "level": level,
            "correct_count": correct,
            "total_count": total,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.get_json()["data"]


def test_quiz_results_list_filters_and_pagination(client, csrf_headers):
    first = _post_quiz(client, csrf_headers, "quiz-a", 1, 3, 4)
    second = _post_quiz(client, csrf_headers, "quiz-b", 2, 1, 2)
    third = _post_quiz(client, csrf_headers, "quiz-a", 2, 4, 5)

    all_results = client.get("/api/learning/quiz-results").get_json()
    assert [item["id"] for item in all_results["data"]] == [
        third["id"],
        second["id"],
        first["id"],
    ]
    assert all_results["meta"]["pass_score"] == 70

    quiz_a = client.get("/api/learning/quiz-results?quiz_key=quiz-a").get_json()
    assert [item["id"] for item in quiz_a["data"]] == [third["id"], first["id"]]

    level_two = client.get("/api/learning/quiz-results?level=2").get_json()
    assert [item["id"] for item in level_two["data"]] == [third["id"], second["id"]]

    combined = client.get(
        "/api/learning/quiz-results?quiz_key=quiz-a&level=2"
    ).get_json()
    assert [item["id"] for item in combined["data"]] == [third["id"]]
    assert combined["meta"]["total"] == 1

    page = client.get("/api/learning/quiz-results?limit=1&offset=1").get_json()
    assert [item["id"] for item in page["data"]] == [second["id"]]
    assert page["meta"] == {
        "count": 1,
        "total": 3,
        "limit": 1,
        "offset": 1,
        "pass_score": 70,
    }


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("level=0", "level"),
        ("level=abc", "level"),
        ("quiz_key=Bad Key!", "quiz_key"),
        ("limit=0", "limit"),
        ("offset=-1", "offset"),
    ],
)
def test_quiz_results_list_rejects_invalid_query(client, query, field):
    response = client.get(f"/api/learning/quiz-results?{query}")
    assert response.status_code == 422
    assert field in response.get_json()["error"]["fields"]
