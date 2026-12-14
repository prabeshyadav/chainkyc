from blockchain.contracts import kyc_registry


def has_access(user_wallet, bank_wallet):
    return kyc_registry.functions.hasAccess(
        user_wallet,
        bank_wallet,
    ).call()
