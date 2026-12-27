import hashlib

from src.ingestion.inventory import calculate_checksum


def test_checksum_correctness(tmp_path):

    file = tmp_path / "sample.txt"
    file.write_bytes(b"CreditIQ")

    expected = hashlib.sha256(
        b"CreditIQ"
    ).hexdigest()

    assert calculate_checksum(file) == expected


def test_checksum_consistency(tmp_path):

    file = tmp_path / "sample.txt"
    file.write_bytes(b"CreditIQ")

    assert (
        calculate_checksum(file)
        == calculate_checksum(file)
    )


def test_checksum_detects_changes(tmp_path):

    file = tmp_path / "sample.txt"

    file.write_bytes(b"Original data")
    original = calculate_checksum(file)

    file.write_bytes(b"Modified data")
    modified = calculate_checksum(file)

    assert original != modified


def test_empty_file_checksum(tmp_path):

    file = tmp_path / "empty.txt"
    file.touch()

    assert calculate_checksum(file) == (
        hashlib.sha256(b"").hexdigest()
    )