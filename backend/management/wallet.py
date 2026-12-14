from eth_account import Account
from eth_account.messages import encode_defunct


def recover_wallet(signature: str, message: str) -> str:
    """
    Recover the Ethereum wallet address that signed the message.
    """

    address = Account.recover_message(
        encode_defunct(text=message),
        signature=signature,
    )

    return address.lower()


def login_message(nonce: str) -> str:
    """
    Return the text a wallet signs to log in with the given nonce.
    """

    return (
        "Sign in with your wallet.\n\n"
        "This request will not trigger a blockchain transaction or cost any gas.\n\n"
        f"Nonce: {nonce}"
    )
