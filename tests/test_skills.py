import pytest

from job_radar.skills import default_skills, extract_skills, german_level


def test_at_least_80_skills():
    assert len(default_skills()) >= 80


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Python, SQL and PySpark", {"Python", "SQL", "PySpark", "Spark"}),
        ("Experience with AWS Glue and S3", {"AWS Glue", "S3", "AWS"}),
        ("<ul><li>Airflow</li><li>dbt</li></ul>", {"Airflow", "dbt"}),
        ("We use Cloud Composer on GCP", {"Cloud Composer", "Airflow", "GCP"}),
        ("PostgreSQL and MongoDB", {"PostgreSQL", "SQL", "MongoDB", "NoSQL"}),
        ("Build RAG pipelines with LangChain", {"RAG", "LangChain", "LLMs", "AI / KI"}),
        ("Python, Go, Kubernetes", {"Python", "Go", "Kubernetes"}),
        ("Python, R, SQL", {"Python", "R", "SQL"}),
        ("Erfahrung mit Datenpipelines und Datenqualität", {"ETL / ELT", "Data Quality"}),
    ],
)
def test_finds_skills(text, expected):
    assert expected <= extract_skills(text)


@pytest.mark.parametrize(
    "text, not_expected",
    [
        ("JavaScript frontend", "Java"),
        ("a scalable platform", "Scala"),
        ("MySQL database", "NoSQL"),
        ("Let's go, team! Go to market fast", "Go"),
        ("our R&D department", "R"),
        ("the rest of the team", "REST APIs"),
        ("we design a snowflake schema", "Snowflake"),
        ("HTML and CSS", "Machine Learning"),
        ("Deutsche Bahn in Deutschland", "German"),
        ("a leading German company", "German"),
        ("drag and drop", "RAG"),
    ],
)
def test_no_false_positives(text, not_expected):
    assert not_expected not in extract_skills(text)


@pytest.mark.parametrize(
    "text, level",
    [
        ("Sehr gute Deutschkenntnisse (C1) erforderlich", "C1"),
        ("Fließend Deutsch und gutes Englisch", "C1"),
        ("German B2 required", "B2"),
        ("Very good German skills", "B2"),
        ("Basic German is a plus", "A2"),
        ("German language skills required", "B1"),
        ("Native German speaker", "C2"),
        ("English only, no German needed... just kidding: German (A2)", "A2"),
        ("English-speaking team", None),
    ],
)
def test_german_level(text, level):
    assert german_level(text) == level


def test_cv_style_lines():
    text = "References: Prakash K R, Data Engineer. Languages: German: Basic Proficiency (A2)"
    found = extract_skills(text)
    assert "R" not in found
    assert "German" in found
    assert german_level(text) == "A2"


def test_language_list_with_colon():
    assert {"R", "Go"} <= extract_skills("Languages: R, Python. Backend: Go, Rust")


def test_level_of_english_is_not_taken_for_german():
    assert german_level("English: Native/Fluent (C2) German: Basic Proficiency (A2)") == "A2"
    assert german_level("Fluent German and English C2") == "C1"
