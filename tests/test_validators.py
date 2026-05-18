import pytest
from src.pipeline.validators.ucp600 import UCP600Validator
from src.pipeline.validators.field_validator import FieldValidator


class TestUCP600Validator:
    def test_validator_creation(self):
        validator = UCP600Validator()
        assert validator is not None

    def test_required_fields_check(self):
        validator = UCP600Validator()
        entities = {
            "beneficiary": "ACME Corp",
            "amount": "50000.00",
            "currency": "USD",
            "expiry_date": "2025-12-31",
        }
        result = validator.validate(entities)
        assert result is not None

    def test_missing_required_fields(self):
        validator = UCP600Validator()
        entities = {"beneficiary": "ACME Corp"}
        result = validator.validate(entities)
        assert any(not r.passed for r in result.checks)


class TestFieldValidator:
    def test_field_validator_creation(self):
        fv = FieldValidator()
        assert fv is not None

    def test_amount_consistency(self):
        fv = FieldValidator()
        entities = {
            "lc_amount": "50000.00",
            "invoice_amount": "50000.00",
            "currency": "USD",
        }
        result = fv.validate(entities)
        assert result is not None
