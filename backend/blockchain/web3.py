from django.conf import settings
from web3 import Web3

w3 = Web3(Web3.HTTPProvider(settings.BLOCKCHAIN_RPC_URL))


def is_connected():
    return w3.is_connected()

