from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from blockchain.contracts import LazyContract


@override_settings(KYC_REGISTRY_ADDRESS=None)
class LazyContractTests(SimpleTestCase):
    def test_special_attribute_lookup_does_not_build_the_contract(self):
        contract = LazyContract("KYC_REGISTRY_ADDRESS", [])

        self.assertFalse(hasattr(contract, "__func__"))

    def test_using_an_unconfigured_contract_still_fails_clearly(self):
        contract = LazyContract("KYC_REGISTRY_ADDRESS", [])

        with self.assertRaises(ImproperlyConfigured):
            contract.functions
