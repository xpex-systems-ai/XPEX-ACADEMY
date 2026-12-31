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
