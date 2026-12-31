import pytest
from src.services.courses.transfer.storage_utils import storage_s3_options


def test_supabase_sigv4_and_explicit_region(monkeypatch):
    endpoint = "https://synthetic.storage.supabase.co/storage/v1/s3"
    monkeypatch.delenv("LEARNHOUSE_S3_API_REGION", raising=False)
    with pytest.raises(ValueError, match="explicit project region"):
        storage_s3_options(endpoint)
    monkeypatch.setenv("LEARNHOUSE_S3_API_REGION", "sa-east-1")
    result = storage_s3_options(endpoint)
    assert result["region_name"] == "sa-east-1"
    assert result["config"].signature_version == "s3v4"
    assert result["config"].s3["addressing_style"] == "path"


def test_backblaze_sigv4_and_regional_endpoint(monkeypatch):
    endpoint = "https://s3.us-west-004.backblazeb2.com"
    monkeypatch.delenv("LEARNHOUSE_S3_API_REGION", raising=False)
    with pytest.raises(ValueError, match="explicit region"):
        storage_s3_options(endpoint)
    monkeypatch.setenv("LEARNHOUSE_S3_API_REGION", "auto")
    with pytest.raises(ValueError, match="explicit region"):
        storage_s3_options(endpoint)
    monkeypatch.setenv("LEARNHOUSE_S3_API_REGION", "us-west-004")
    config = storage_s3_options(endpoint)
    assert config["region_name"] == "us-west-004"
    assert config["config"].signature_version == "s3v4"
    assert config["config"].s3["addressing_style"] == "path"


@pytest.mark.parametrize("endpoint", [
    "http://s3.us-west-004.backblazeb2.com",
    "https://s3.us-west-004.backblazeb2.com/bucket",
    "https://bucket.s3.us-west-004.backblazeb2.com",
    "https://s3.us-west-004.backblazeb2.com?wrong=yes",
])
def test_backblaze_rejects_endpoint_ambiguity(monkeypatch, endpoint):
    monkeypatch.setenv("LEARNHOUSE_S3_API_REGION", "us-west-004")
    with pytest.raises(ValueError, match="HTTPS regional"):
        storage_s3_options(endpoint)
